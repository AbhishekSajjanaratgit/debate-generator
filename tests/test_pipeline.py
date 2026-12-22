"""Runs whole debates through the worker with fake Groq and Tavily services."""

import re
from datetime import timedelta

import groq
import httpx
import pytest
from django.db import connection
from django.utils import timezone

from debates.models import Debate, Status
from debates.worker import claim_next_debate, process
from fact_checker.models import FactCheck
from fact_checker.services.source_retriever import SearchUnavailable

LIE = "Homework was invented in 1905."
NASA = {"title": "History", "url": "https://www.nasa.gov/history", "content": "It is older."}


def pair(text):
    return {"for": f"FOR {text}.", "against": f"AGAINST {text}."}


def draft(**changes):
    def argument(side, i):
        lie = f" {LIE}" if (side, i) == ("FOR", 1) else ""
        return {"argument": f"{side} point {i}.{lie}", "supporting_evidence": "Think about it."}

    data = {
        "rejection_reason": None,
        "openings": pair("opens"),
        "arguments": [
            {"for": argument("FOR", i), "against": argument("AGAINST", i)} for i in (1, 2, 3)
        ],
        "rebuttals": [pair("replies"), pair("replies again")],
        "closings": pair("closes"),
        "winner_reason": "Better reasoning.",
    }
    return data | changes


def find_lie(prompt):
    """A fake extractor: reports the lie whenever the text contains it."""
    match = re.search(rf"(\d+)\. {re.escape(LIE)}", prompt)
    if not match:
        return {"claims": []}
    return {
        "claims": [
            {"sentence_number": int(match[1]), "claim": "It began in 1905", "kind": "FACTUAL"}
        ]
    }


CONTRADICTS = {
    "reviews": [
        {
            "claim_number": 1,
            "stances": [{"source_number": 1, "stance": "CONTRADICTS"}],
            "explanation": "The source disagrees.",
        }
    ]
}


def rewrite(new_text):
    def answer(prompt):
        statement_id = int(re.search(r"\[statement_id (\d+)\] It began", prompt)[1])
        item = {"statement_id": statement_id, "content": new_text, "supporting_evidence": None}
        return {"statements": [item], "winner_reason": "Still better."}

    return answer


@pytest.fixture
def services(groq_api, web):
    groq_api.answers = {
        "DebateDraft": [draft()],
        "ExtractedClaims": [find_lie],
        "EvidenceReview": [CONTRADICTS],
        "Revision": [rewrite("Homework has a long history.")],
        "Verdict": [{"reason": "Stronger case.", "winner": "AGAINST"}],
    }
    web.results = [NASA]
    return groq_api


def start(user, topic, winner):
    debate = Debate.objects.create(user=user, topic=topic, preferred_winner=winner)
    return work(debate)


def work(debate):
    process(claim_next_debate())
    debate.refresh_from_db()
    return debate


def text_of(debate, side):
    return " ".join(s.content for s in debate.statements.filter(side=side))


def test_chosen_winner_is_corrected(user, topic, services):
    debate = start(user, topic, "FOR")

    assert (debate.status, debate.actual_winner) == ("COMPLETED", "FOR")
    assert debate.winner_reason == "Still better."
    assert LIE not in text_of(debate, "FOR")
    assert debate.statements.get(revised=True).content == "Homework has a long history."
    assert not FactCheck.objects.filter(classification="CONTRADICTED").exists()


def test_claim_is_deleted_when_rewrite_is_still_false(user, topic, services):
    services.answers["Revision"] = [rewrite(f"A calmer point. {LIE}")]
    debate = start(user, topic, "FOR")

    assert debate.status == "COMPLETED"
    assert debate.statements.get(revised=True).content == "A calmer point."
    assert not FactCheck.objects.exists()


def test_argument_with_nothing_left_is_dropped(user, topic, services):
    services.answers["Revision"] = [rewrite(LIE)]
    debate = start(user, topic, "FOR")

    assert debate.status == "COMPLETED"
    assert debate.statements.filter(side="FOR", kind="ARGUMENT").count() == 2


def test_unsupportable_side_has_no_winner(user, topic, services):
    opening = {"for": LIE, "against": "AGAINST opens."}
    services.answers["DebateDraft"] = [draft(openings=opening)]
    services.answers["Revision"] = [rewrite(LIE)]
    debate = start(user, topic, "FOR")

    assert (debate.status, debate.error_code) == ("FAILED", "winner_not_supportable")
    assert debate.actual_winner is None


def test_other_sides_false_claim_stays_labelled(user, topic, services):
    debate = start(user, topic, "AGAINST")

    assert (debate.status, debate.actual_winner) == ("COMPLETED", "AGAINST")
    assert LIE in text_of(debate, "FOR")
    assert FactCheck.objects.get().classification == "CONTRADICTED"
    assert "Revision" not in services.names()


def test_ai_decides_judges_after_fact_check(user, topic, services):
    debate = start(user, topic, "AI_DECIDES")

    assert (debate.status, debate.actual_winner) == ("COMPLETED", "AGAINST")
    assert LIE in text_of(debate, "FOR")
    name, prompt, _ = services.calls[-1]
    assert name == "Verdict"
    assert "FOR: It began in 1905 (CONTRADICTED)" in prompt


def test_fact_check_does_not_depend_on_chosen_winner(user, topic, services, web):
    seen = []
    for winner in ("FOR", "AGAINST", "AI_DECIDES"):
        services.calls.clear()
        web.queries.clear()
        start(user, topic, winner)
        # Look only at the first check of both sides, before any correction.
        names = services.names()
        end = names.index("Revision") if "Revision" in names else len(names)
        checks = [
            prompt
            for name, prompt, _ in services.calls[:end]
            if name in ("ExtractedClaims", "EvidenceReview")
        ]
        seen.append((checks, web.queries[0]))

    assert seen[0] == seen[1] == seen[2]


def test_search_outage_keeps_the_debate(user, topic, services, web):
    web.results = SearchUnavailable()
    debate = start(user, topic, "AI_DECIDES")

    assert (debate.status, debate.fact_check_status) == ("COMPLETED", "FAILED")
    assert "Not available" in services.calls[-1][1]


def test_rejected_topic(user, topic, services):
    services.answers["DebateDraft"] = [draft(rejection_reason="Meaningless")]

    assert start(user, topic, "FOR").error_code == "topic_rejected"


def test_wrong_structure_fails_after_three_attempts(user, topic, services):
    services.answers["DebateDraft"] = [draft(arguments=[])]
    debate = start(user, topic, "FOR")
    for _ in range(2):
        assert debate.status == "GENERATING"
        assert claim_next_debate() is None
        Debate.objects.update(next_attempt_at=timezone.now())
        debate = work(debate)

    assert (debate.status, debate.error_code) == ("FAILED", "ai_invalid_response")


def test_long_rate_limit_reschedules(user, topic, services):
    response = httpx.Response(
        429, headers={"retry-after": "600"}, request=httpx.Request("POST", "https://x.test")
    )
    services.answers["DebateDraft"] = [groq.RateLimitError("slow", response=response, body=None)]
    debate = start(user, topic, "FOR")

    assert (debate.status, debate.attempts) == ("GENERATING", 0)
    assert debate.next_attempt_at > timezone.now() + timedelta(minutes=9)


def test_debate_deleted_while_running(user, topic, services):
    def delete_then_answer(prompt):
        Debate.objects.all().delete()
        return draft()

    services.answers["DebateDraft"] = [delete_then_answer]
    Debate.objects.create(user=user, topic=topic, preferred_winner="FOR")
    process(claim_next_debate())

    assert not Debate.objects.exists()


def test_expired_lease_is_picked_up_again(user, topic):
    Debate.objects.create(user=user, topic=topic, preferred_winner="FOR")

    assert claim_next_debate()
    assert claim_next_debate() is None
    Debate.objects.update(next_attempt_at=timezone.now())
    assert claim_next_debate().attempts == 2


@pytest.mark.django_db(transaction=True)
def test_two_workers_never_take_the_same_debate(user, topic):
    debate = Debate.objects.create(user=user, topic=topic, preferred_winner="FOR")
    other = connection.copy()
    try:
        # Another worker holds the row lock on its own connection.
        other.set_autocommit(False)
        with other.cursor() as cursor:
            cursor.execute("SELECT id FROM debates_debate WHERE id = %s FOR UPDATE", [debate.pk])
        assert claim_next_debate() is None
        other.rollback()
        assert claim_next_debate() == debate
    finally:
        other.close()


def test_results_through_the_api(api, other_api, user, topic, services):
    debate = start(user, topic, "AGAINST")
    base = f"/api/v1/debates/{debate.pk}/"

    speakers = api.get(base).json()["participants"]
    assert [speaker["side"] for speaker in speakers] == ["FOR", "AGAINST"]
    assert len(speakers[0]["arguments"]) == 3
    assert len(speakers[0]["rebuttals"]) == 2

    summary = api.get(base + "fact-check/").json()
    assert summary["counts"]["CONTRADICTED"] == 1

    claim = api.get(base + "claims/").json()[0]
    assert (claim["side"], claim["source_count"]) == ("FOR", 1)

    sources = f"/api/v1/claims/{claim['id']}/sources/"
    assert api.get(sources).json()[0]["url"] == NASA["url"]
    assert other_api.get(sources).status_code == 404
    assert Status.COMPLETED == debate.status
