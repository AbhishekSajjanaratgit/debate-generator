"""Runs one debate through its stages. Each stage saves its result before the next begins."""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ai_services.exceptions import AIRateLimited, AIServiceError
from ai_services.services.debate_generator import generate_debate, judge_debate, revise_statements
from fact_checker.models import Classification, FactCheck
from fact_checker.services.checker import StatementText, check_statements, save_claims
from fact_checker.services.sentences import remove_sentences
from fact_checker.services.source_retriever import SearchUnavailable

from .models import (
    Debate,
    DebateStatement,
    FactCheckStatus,
    PreferredWinner,
    Side,
    Status,
)

LEASE = timedelta(minutes=15)
MAX_ATTEMPTS = 3
Kind = DebateStatement.Kind


class PipelineFailure(Exception):
    """The debate cannot be finished, and trying again would not help."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class DebateLost(Exception):
    """The debate was deleted, or another worker took it over."""


def run(debate):
    stages = {
        Status.QUEUED: _start,
        Status.GENERATING: _generate,
        Status.FACT_CHECKING: _fact_check,
        Status.REVISING: _correct_chosen_side,
        Status.EVALUATING: _evaluate,
    }
    while debate.status in stages:
        stages[debate.status](debate)


def lock(debate):
    """Lock the row and make sure this worker still owns the debate."""
    current = Debate.objects.select_for_update().filter(pk=debate.pk).first()
    if current is None or (current.status, current.attempts) != (debate.status, debate.attempts):
        raise DebateLost
    return current


def _advance(debate, status, **changes):
    """Move to the next stage. Call it inside a transaction, after lock()."""
    if status == Status.COMPLETED:
        changes["completed_at"] = timezone.now()
    changes.update(status=status, next_attempt_at=timezone.now() + LEASE)
    for name, value in changes.items():
        setattr(debate, name, value)
    debate.save(update_fields=list(changes))


def _start(debate):
    with transaction.atomic():
        lock(debate)
        _advance(debate, Status.GENERATING, model_name=settings.GROQ_MODEL)


# Stage 1: write the debate


def _generate(debate):
    draft = generate_debate(debate.topic.title, debate.preferred_winner, debate.rounds)
    if draft.rejection_reason:
        raise PipelineFailure("topic_rejected")

    changes = {}
    if debate.preferred_winner != PreferredWinner.AI_DECIDES:
        # The user's choice decides the winner, never the AI's answer.
        changes = {"actual_winner": debate.preferred_winner, "winner_reason": draft.winner_reason}

    with transaction.atomic():
        lock(debate)
        debate.statements.all().delete()
        DebateStatement.objects.bulk_create(_build_statements(debate, draft))
        _advance(debate, Status.FACT_CHECKING, **changes)


def _build_statements(debate, draft):
    """Turn the draft into rows, in speaking order: FOR first, then AGAINST."""
    turns = [(Kind.OPENING, 1, draft.openings)]
    turns += [(Kind.ARGUMENT, i, pair) for i, pair in enumerate(draft.arguments, start=1)]
    turns += [(Kind.REBUTTAL, i, pair) for i, pair in enumerate(draft.rebuttals, start=1)]
    turns.append((Kind.CLOSING, 1, draft.closings))

    statements = []
    for kind, number, pair in turns:
        for side, words in ((Side.FOR, pair.for_side), (Side.AGAINST, pair.against)):
            is_argument = kind == Kind.ARGUMENT
            statements.append(
                DebateStatement(
                    debate=debate,
                    side=side,
                    kind=kind,
                    round=number,
                    sequence=len(statements) + 1,
                    content=words.argument if is_argument else words,
                    supporting_evidence=words.supporting_evidence if is_argument else "",
                )
            )
    return statements


# Stage 2: check the facts of both sides


def _fact_check(debate):
    claims, result = [], FactCheckStatus.COMPLETED
    try:
        for side in Side.values:
            # The checker gets only ids and text. It never learns who should win.
            texts = [_as_text(statement) for statement in debate.statements.filter(side=side)]
            claims += check_statements(texts)
    except SearchUnavailable:
        claims, result = [], FactCheckStatus.FAILED
    except AIServiceError as exc:
        if not _give_up(debate, exc):
            raise
        claims, result = [], FactCheckStatus.FAILED

    with transaction.atomic():
        lock(debate)
        FactCheck.objects.filter(statement__debate=debate).delete()
        save_claims(claims)
        if debate.preferred_winner == PreferredWinner.AI_DECIDES:
            next_status = Status.EVALUATING
        elif _contradicted_claims(debate).exists():
            next_status = Status.REVISING
        else:
            next_status = Status.COMPLETED
        _advance(debate, next_status, fact_check_status=result)


def _as_text(statement):
    return StatementText(statement.pk, statement.content, statement.supporting_evidence)


def _give_up(debate, exc):
    return not isinstance(exc, AIRateLimited) and debate.attempts >= MAX_ATTEMPTS


# Stage 3a: the user chose a winner, so remove that side's false claims


def _contradicted_claims(debate):
    return FactCheck.objects.filter(
        statement__debate=debate,
        statement__side=debate.preferred_winner,
        classification=Classification.CONTRADICTED,
    )


def _correct_chosen_side(debate):
    statements = {s.pk: s for s in debate.statements.filter(side=debate.preferred_winner)}
    old_claims = list(_contradicted_claims(debate).prefetch_related("sources"))
    texts, new_claims, reason = _rewrite(debate, statements, old_claims)

    # Whatever is still false after the rewrite is deleted, sentence by sentence.
    false_sentences = {(claim.statement_id, claim.quote) for claim in old_claims}
    false_sentences |= {
        (claim.statement_id, claim.quote)
        for claim in new_claims
        if claim.classification == Classification.CONTRADICTED
    }
    changed = []
    for pk, statement in statements.items():
        text = texts.get(pk, _as_text(statement))
        sentences = {quote for statement_id, quote in false_sentences if statement_id == pk}
        content = remove_sentences(text.content, sentences)
        evidence = remove_sentences(text.supporting_evidence, sentences)
        if (content, evidence) != (statement.content, statement.supporting_evidence):
            statement.content, statement.supporting_evidence = content, evidence
            statement.revised = True
            changed.append(statement)

    dropped = [statement for statement in changed if not statement.content]
    _require_a_case(statements.values(), dropped)

    kept_ids = {statement.pk for statement in statements.values() if statement not in dropped}
    kept_claims = [
        claim
        for claim in new_claims
        if claim.statement_id in kept_ids
        and (claim.statement_id, claim.quote) not in false_sentences
    ]
    with transaction.atomic():
        lock(debate)
        FactCheck.objects.filter(statement__in=texts).delete()
        _contradicted_claims(debate).delete()
        DebateStatement.objects.filter(pk__in=[statement.pk for statement in dropped]).delete()
        for statement in changed:
            if statement not in dropped:
                statement.save(update_fields=["content", "supporting_evidence", "revised"])
        save_claims(kept_claims)
        _advance(debate, Status.COMPLETED, winner_reason=reason)


def _rewrite(debate, statements, false_claims):
    """Return (new texts by statement id, their claims, winner reason).

    If the rewrite or its re-check is impossible, return no new texts. The caller then
    deletes the false sentences from the original text.
    """
    transcript = "\n\n".join(
        f"[statement_id {s.pk}] {s.kind}\ncontent: {s.content}\n"
        f"supporting_evidence: {s.supporting_evidence or 'none'}"
        for s in statements.values()
    )
    problems = "\n\n".join(
        f"[statement_id {claim.statement_id}] {claim.claim_text}\n"
        + "\n".join(f"Source says: {source.snippet}" for source in claim.sources.all())
        for claim in false_claims
    )
    try:
        revision = revise_statements(
            debate.topic.title, debate.preferred_winner, transcript, problems, set(statements)
        )
        texts = {
            item.statement_id: StatementText(
                item.statement_id,
                item.content,
                # Only arguments have evidence.
                (item.supporting_evidence or "")
                if statements[item.statement_id].kind == Kind.ARGUMENT
                else "",
            )
            for item in revision.statements
        }
        return texts, check_statements(list(texts.values())), revision.winner_reason
    except SearchUnavailable:
        return {}, [], debate.winner_reason
    except AIServiceError as exc:
        if not _give_up(debate, exc):
            raise
        return {}, [], debate.winner_reason


def _require_a_case(statements, dropped):
    remaining = [statement.kind for statement in statements if statement not in dropped]
    if not {Kind.OPENING, Kind.ARGUMENT, Kind.CLOSING} <= set(remaining):
        raise PipelineFailure("winner_not_supportable")


# Stage 3b: the user chose AI_DECIDES, so judge the debate


def _evaluate(debate):
    transcript = "\n\n".join(
        f"{s.side} {s.kind}: {s.content} {s.supporting_evidence}".strip()
        for s in debate.statements.all()
    )
    if debate.fact_check_status == FactCheckStatus.COMPLETED:
        checks = FactCheck.objects.filter(statement__debate=debate).select_related("statement")
        fact_check = "\n".join(
            f"{check.statement.side}: {check.claim_text} ({check.classification})"
            for check in checks
        )
    else:
        fact_check = "Not available. Judge argument quality alone and say so in the reason."

    verdict = judge_debate(debate.topic.title, transcript, fact_check or "No claims were found.")
    with transaction.atomic():
        lock(debate)
        _advance(
            debate,
            Status.COMPLETED,
            actual_winner=verdict.winner,
            winner_reason=verdict.reason,
        )
