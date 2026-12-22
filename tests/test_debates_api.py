import pytest

from debates.models import Debate, Status

URL = "/api/v1/debates/"


@pytest.fixture
def debate(user, topic):
    return Debate.objects.create(user=user, topic=topic, preferred_winner="FOR")


def test_create_queues_a_debate(api, topic):
    response = api.post(URL, {"topic_id": topic.pk, "preferred_winner": "AI_DECIDES"})

    assert response.status_code == 202
    assert response.json()["status"] == "QUEUED"
    assert response.json()["rounds"] == 2


@pytest.mark.parametrize("change", [{"preferred_winner": "ME"}, {"topic_id": 999}, {"rounds": 4}])
def test_invalid_request(api, topic, change):
    data = {"topic_id": topic.pk, "preferred_winner": "FOR"} | change

    assert api.post(URL, data).status_code == 400


def test_cannot_use_another_users_topic(other_api, topic):
    data = {"topic_id": topic.pk, "preferred_winner": "FOR"}

    assert other_api.post(URL, data).status_code == 400


def test_one_active_debate_at_a_time(api, topic, debate):
    data = {"topic_id": topic.pk, "preferred_winner": "FOR"}
    response = api.post(URL, data)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "debate_in_progress"

    Debate.objects.update(status=Status.COMPLETED)
    assert api.post(URL, data).status_code == 202


def test_history_and_delete(api, debate):
    assert api.get(URL).json()["count"] == 1
    assert api.get(f"{URL}{debate.pk}/").status_code == 200
    assert api.delete(f"{URL}{debate.pk}/").status_code == 204
    assert api.get(URL).json()["count"] == 0


def test_failed_debate_explains_itself(api, debate):
    Debate.objects.update(status=Status.FAILED, error_code="winner_not_supportable")
    body = api.get(f"{URL}{debate.pk}/").json()

    assert body["actual_winner"] is None
    assert "truthful" in body["error_message"]


def test_other_users_get_404(other_api, debate):
    base = f"{URL}{debate.pk}/"

    assert other_api.get(URL).json()["count"] == 0
    assert other_api.get(base).status_code == 404
    assert other_api.delete(base).status_code == 404
    assert other_api.get(base + "fact-check/").status_code == 404
    assert other_api.get(base + "claims/").status_code == 404
