import json
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from ai_services.clients import groq_client
from fact_checker.services import source_retriever
from topics.models import Origin, Topic


@pytest.fixture(autouse=True)
def clean_throttles():
    cache.clear()


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("asha@example.com", "correct-horse-9")


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def other_api(db):
    other = get_user_model().objects.create_user("ravi@example.com", "correct-horse-9")
    client = APIClient()
    client.force_authenticate(other)
    return client


@pytest.fixture
def topic(user):
    return Topic.objects.create(
        created_by=user, title="Homework should be banned", origin=Origin.CUSTOM
    )


class FakeGroq:
    """Stands in for Groq. `answers` maps a response name to a list of answers, used in order.

    An answer is JSON data, raw text, an exception to raise, or a function of the user prompt.
    The last answer is repeated when the list runs out.
    """

    def __init__(self):
        self.answers = {}
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **request):
        name = request["response_format"]["json_schema"]["name"]
        prompt = request["messages"][1]["content"]
        self.calls.append((name, prompt, request["model"]))
        queue = self.answers[name]
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if callable(answer):
            answer = answer(prompt)
        if isinstance(answer, Exception):
            raise answer
        content = answer if isinstance(answer, str) else json.dumps(answer)
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)

    def names(self):
        return [name for name, _, _ in self.calls]


@pytest.fixture
def groq_api(monkeypatch):
    fake = FakeGroq()
    monkeypatch.setattr(groq_client, "get_client", lambda: fake)
    monkeypatch.setattr(groq_client.time, "sleep", lambda seconds: None)
    return fake


@pytest.fixture
def web(monkeypatch):
    """Stands in for Tavily. Set `web.results` to a list, or to an exception."""
    fake = SimpleNamespace(results=[], queries=[])

    def search(claim):
        fake.queries.append(claim)
        if isinstance(fake.results, Exception):
            raise fake.results
        return fake.results

    monkeypatch.setattr(source_retriever, "_search", search)
    return fake
