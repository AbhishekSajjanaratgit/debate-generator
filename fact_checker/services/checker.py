"""Runs the fact-check: extract claims, find sources, compare, classify."""

from dataclasses import dataclass, field

from django.db import transaction

from fact_checker.models import Classification, FactCheck, Source

from .claim_extractor import extract_claims
from .claim_verifier import classify, compare
from .source_retriever import FoundSource, find_sources


@dataclass
class StatementText:
    id: int
    content: str
    supporting_evidence: str


@dataclass
class CheckedClaim:
    statement_id: int
    claim_text: str
    quote: str
    classification: str
    explanation: str
    sources: list[tuple[FoundSource, str]] = field(default_factory=list)


def check_statements(statements):
    facts, opinions = extract_claims(statements)
    checked = [
        CheckedClaim(*opinion, Classification.OPINION, "This is an opinion, so it was not checked.")
        for opinion in opinions
    ]

    with_sources = []
    for fact in facts:
        sources = find_sources(fact[1])
        if sources:
            with_sources.append((fact, sources))
        else:
            checked.append(
                CheckedClaim(*fact, Classification.UNVERIFIED, "No usable sources were found.")
            )
    if not with_sources:
        return checked

    reviews = compare([(fact[1], sources) for fact, sources in with_sources])
    for (fact, sources), (stances, explanation) in zip(with_sources, reviews, strict=True):
        classification = classify(sources, stances)
        if classification == Classification.UNVERIFIED:
            explanation += " No recognised source settles this claim."
        checked.append(
            CheckedClaim(
                *fact, classification, explanation, list(zip(sources, stances, strict=True))
            )
        )
    return checked


@transaction.atomic
def save_claims(claims):
    for claim in claims:
        fact_check = FactCheck.objects.create(
            statement_id=claim.statement_id,
            claim_text=claim.claim_text,
            quote=claim.quote,
            classification=claim.classification,
            explanation=claim.explanation,
        )
        Source.objects.bulk_create(
            Source(fact_check=fact_check, stance=stance, **vars(source))
            for source, stance in claim.sources
        )
