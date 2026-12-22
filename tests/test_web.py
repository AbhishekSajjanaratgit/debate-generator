import re

from django.contrib.staticfiles import finders
from django.urls import reverse


def test_home_page_has_the_title(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "<title>debate_generator007</title>" in response.content.decode()


def test_every_file_the_page_uses_exists(client):
    page = client.get(reverse("home")).content.decode()
    files = set(re.findall(r'"/static/([^"]+)"', page))

    assert "web/app.js" in files
    assert [name for name in files if not finders.find(name)] == []


def test_scripts_only_import_files_that_exist():
    for name in ("app", "api", "dom", "debate"):
        path = finders.find(f"web/{name}.js")
        source = open(path, encoding="utf-8").read()
        for imported in re.findall(r'from "\./([^"]+)"', source):
            assert finders.find(f"web/{imported}"), f"{name}.js imports {imported}"


def test_pages_never_insert_raw_html():
    for name in ("app", "api", "dom", "debate"):
        source = open(finders.find(f"web/{name}.js"), encoding="utf-8").read()

        assert "innerHTML" not in source
