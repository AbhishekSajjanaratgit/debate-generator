import pytest

from fact_checker.models import Classification, Stance
from fact_checker.services.checker import StatementText, check_statements
from fact_checker.services.claim_verifier import classify
from fact_checker.services.sentences import remove_sentences, split_sentences
from fact_checker.services.source_retriever import (
    FoundSource,
    SearchUnavailable,
    find_sources,
    public_host,
)
from fact_checker.trusted_domains import quality_tier

STATEMENTS = [StatementText(7, "The sky is blue. Blue is lovely.", "")]
CLAIMS = {
    "claims": [
        {"sentence_number": 1, "claim": "The sky is blue", "kind": "FACTUAL"},
        {"sentence_number": 2, "claim": "Blue is lovely", "kind": "OPINION"},
    ]
}
NASA = {"title": "Sky", "url": "https://www.nasa.gov/sky", "content": "The sky looks blue."}
BLOG = {"title": "Blog", "url": "https://blog.example.com/", "content": "The sky is green."}


def review(*stances):
    listed = [{"source_number": i, "stance": s} for i, s in enumerate(stances, start=1)]
    return {"reviews": [{"claim_number": 1, "stances": listed, "explanation": "Because."}]}


def source(tier):
    return FoundSource("t", "https://a.gov/", "a.gov", None, "s", tier)


@pytest.mark.parametrize(
    ("tiers", "stances", "expected"),
    [
        ([1], ["SUPPORTS"], "VERIFIED"),
        ([2], ["CONTRADICTS"], "CONTRADICTED"),
        ([1, 2], ["SUPPORTS", "CONTRADICTS"], "DISPUTED"),
        ([1], ["NEUTRAL"], "UNVERIFIED"),
        ([3], ["CONTRADICTS"], "UNVERIFIED"),
        ([1, 3], ["SUPPORTS", "CONTRADICTS"], "VERIFIED"),
        ([], [], "UNVERIFIED"),
    ],
)
def test_classification_rules(tiers, stances, expected):
    assert classify([source(t) for t in tiers], [Stance(s) for s in stances]) == expected


def test_full_check(groq_api, web):
    groq_api.answers = {"ExtractedClaims": [CLAIMS], "EvidenceReview": [review("SUPPORTS")]}
    web.results = [BLOG, NASA]
    opinion, fact = check_statements(STATEMENTS)

    assert opinion.classification == Classification.OPINION
    assert fact.classification == Classification.VERIFIED
    assert (fact.statement_id, fact.quote) == (7, "The sky is blue.")
    assert [found.publisher for found, _ in fact.sources] == ["nasa.gov", "blog.example.com"]
    assert web.queries == ["The sky is blue"]
    assert groq_api.calls[0][2] == "extraction-model"


def test_no_sources(groq_api, web):
    groq_api.answers = {"ExtractedClaims": [CLAIMS]}

    assert check_statements(STATEMENTS)[-1].classification == Classification.UNVERIFIED


def test_search_outage(groq_api, web):
    groq_api.answers = {"ExtractedClaims": [CLAIMS]}
    web.results = SearchUnavailable()

    with pytest.raises(SearchUnavailable):
        check_statements(STATEMENTS)


def test_unusable_results_are_dropped(web):
    web.results = [NASA | {"url": "http://nasa.gov/"}, NASA | {"content": ""}, NASA, NASA]

    assert [found.url for found in find_sources("claim")] == [NASA["url"]]


@pytest.mark.parametrize(
    "url",
    [
        "http://nasa.gov/",
        "https://localhost/",
        "https://127.0.0.1/",
        "https://[::1]/",
        "https://user@nasa.gov/",
        "https://nasa.gov:8443/",
        "javascript:alert(1)",
        "not a url",
        "",
    ],
)
def test_invalid_source_urls(url):
    assert public_host(url) is None


@pytest.mark.parametrize(
    ("host", "tier"),
    [
        ("www.nasa.gov", 1),
        ("mohfw.gov.in", 1),
        ("www.iitb.ac.in", 1),
        ("who.int", 1),
        ("www.reuters.com", 2),
        ("notreuters.com", 3),
        ("nasa.gov.evil.com", 3),
        ("shop.ac", 3),
    ],
)
def test_quality_tiers(host, tier):
    assert quality_tier(host) == tier


def test_sentences():
    text = "Dr. Rao said so. Costs rose 3.5 percent! Why?"

    assert split_sentences(text) == ["Dr. Rao said so.", "Costs rose 3.5 percent!", "Why?"]
    assert remove_sentences(text, {"Why?"}) == "Dr. Rao said so. Costs rose 3.5 percent!"
    assert remove_sentences("Only one.", {"Only one."}) == ""
