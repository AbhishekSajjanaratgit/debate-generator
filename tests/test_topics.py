import groq
import httpx
import pytest

from topics.models import Topic

URL = "/api/v1/topics/"


def test_categories(api):
    assert len(api.get(URL + "categories/").json()) == 9


def test_suggestions_are_saved(api, groq_api):
    titles = ["Cities should ban cars", "cities should ban cars", "AI should grade exams"]
    groq_api.answers["TopicSuggestions"] = [{"topics": titles}]
    response = api.post(URL + "suggestions/", {"category": "TECHNOLOGY"})

    assert response.status_code == 201
    assert [topic["title"] for topic in response.json()] == [titles[0], titles[2]]
    assert Topic.objects.count() == 2

    api.post(URL + "suggestions/", {"category": "TECHNOLOGY"})
    assert "Cities should ban cars" in groq_api.calls[-1][1]


def test_invalid_category(api, groq_api):
    assert api.post(URL + "suggestions/", {"category": "COOKING"}).status_code == 400
    assert groq_api.calls == []


@pytest.mark.parametrize(
    ("answer", "status", "code"),
    [
        ("not json", 502, "ai_invalid_response"),
        (groq.APIConnectionError(request=httpx.Request("POST", "https://x.test")), 503, None),
    ],
)
def test_ai_problems(api, groq_api, answer, status, code):
    groq_api.answers["TopicSuggestions"] = [answer]
    response = api.post(URL + "suggestions/", {"category": "SCIENCE"})

    assert response.status_code == status
    assert response.json()["error"]["code"] == (code or "ai_unavailable")


def test_custom_topic(api):
    first = api.post(URL, {"title": "Homework should be banned"})
    again = api.post(URL, {"title": "HOMEWORK should be banned"})

    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["id"] == again.json()["id"]


@pytest.mark.parametrize("title", ["", "   ", "Short"])
def test_empty_or_short_title(api, title):
    assert api.post(URL, {"title": title}).status_code == 400
