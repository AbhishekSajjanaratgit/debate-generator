from django.conf import settings

from ai_services.clients.groq_client import generate
from ai_services.prompts.fact_check_prompts import extraction_prompt
from ai_services.validators import ExtractedClaims

from .sentences import split_sentences

MAX_FACTS = 6
MAX_OPINIONS = 3


def extract_claims(statements):
    """Return (facts, opinions). Each item is (statement id, claim, original sentence)."""
    sentences = [
        (statement.id, sentence)
        for statement in statements
        for text in (statement.content, statement.supporting_evidence)
        for sentence in split_sentences(text)
    ]

    def check(result):
        if any(not 1 <= claim.sentence_number <= len(sentences) for claim in result.claims):
            raise ValueError("A claim points to a sentence that does not exist")

    numbered = [(number, text) for number, (_, text) in enumerate(sentences, start=1)]
    result = generate(
        extraction_prompt(numbered, MAX_FACTS),
        ExtractedClaims,
        model=settings.GROQ_EXTRACTION_MODEL,
        max_tokens=2000,
        check=check,
    )

    facts, opinions = [], []
    for item in result.claims:
        statement_id, sentence = sentences[item.sentence_number - 1]
        group = facts if item.kind == "FACTUAL" else opinions
        group.append((statement_id, item.claim, sentence))
    return facts[:MAX_FACTS], opinions[:MAX_OPINIONS]
