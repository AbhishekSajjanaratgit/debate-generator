from ai_services.clients.groq_client import generate
from ai_services.prompts.fact_check_prompts import comparison_prompt
from ai_services.validators import EvidenceReview
from fact_checker.models import Classification, Stance
from fact_checker.trusted_domains import LOWEST_CREDIBLE_TIER


def compare(claims):
    """`claims` is a list of (claim, sources). Return a matching list of (stances, explanation)."""
    numbered = [
        (number, claim, [source.snippet for source in sources])
        for number, (claim, sources) in enumerate(claims, start=1)
    ]
    review = generate(comparison_prompt(numbered), EvidenceReview, max_tokens=2500)
    by_number = {item.claim_number: item for item in review.reviews}

    results = []
    for number, (_, sources) in enumerate(claims, start=1):
        item = by_number.get(number)
        given = {s.source_number: s.stance for s in item.stances} if item else {}
        # Anything the AI skipped counts as neutral.
        stances = [Stance(given.get(i, "NEUTRAL")) for i in range(1, len(sources) + 1)]
        results.append((stances, item.explanation if item else "The evidence was not clear."))
    return results


def classify(sources, stances):
    """Plain rules, not AI. Only credible sources count."""
    credible = {
        stance
        for source, stance in zip(sources, stances, strict=True)
        if source.quality_tier <= LOWEST_CREDIBLE_TIER
    }
    supported = Stance.SUPPORTS in credible
    contradicted = Stance.CONTRADICTS in credible
    if supported and contradicted:
        return Classification.DISPUTED
    if supported:
        return Classification.VERIFIED
    if contradicted:
        return Classification.CONTRADICTED
    return Classification.UNVERIFIED
