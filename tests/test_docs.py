from django.core.management import call_command
from django.urls import reverse


def test_schema_builds_without_warnings(tmp_path):
    call_command(
        "spectacular", "--validate", "--fail-on-warn", "--file", str(tmp_path / "schema.yml")
    )


def test_swagger_page_loads(client):
    response = client.get(reverse("docs"))

    assert response.status_code == 200
    assert b"swagger-ui" in response.content
