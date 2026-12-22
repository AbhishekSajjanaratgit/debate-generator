import pytest
from django.core.management import CommandError, call_command

from fact_checker.services.source_retriever import SearchUnavailable


def test_all_services_work(groq_api, web, capsys):
    groq_api.answers["TopicSuggestions"] = [{"topics": ["Homework should be banned"]}]
    call_command("check_services")

    assert capsys.readouterr().out.count("OK") == 3
    assert [model for _, _, model in groq_api.calls] == ["main-model", "extraction-model"]


def test_failures_are_reported(groq_api, web, capsys):
    groq_api.answers["TopicSuggestions"] = ["not json"]
    web.results = SearchUnavailable()

    with pytest.raises(CommandError):
        call_command("check_services")
    assert capsys.readouterr().out.count("FAILED") == 3
