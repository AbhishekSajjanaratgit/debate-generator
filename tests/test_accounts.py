import pytest
from rest_framework.test import APIClient

from accounts.serializers import RegisterSerializer

pytestmark = pytest.mark.django_db
AUTH = "/api/v1/auth/"
PASSWORD = "correct-horse-9"


@pytest.fixture
def client():
    return APIClient()


def login(client):
    response = client.post(AUTH + "login/", {"email": "Asha@example.com", "password": PASSWORD})
    return response.json()


def test_register(client):
    data = {"email": "New@Example.com", "name": "New", "password": PASSWORD}
    response = client.post(AUTH + "register/", data)

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert "password" not in response.json()


@pytest.mark.parametrize(
    ("email", "password", "field"),
    [("ASHA@example.com", PASSWORD, "email"), ("new@example.com", "12345678", "password")],
)
def test_register_rejects_bad_data(client, user, email, password, field):
    response = client.post(AUTH + "register/", {"email": email, "password": password})

    assert response.status_code == 400
    assert field in response.json()["error"]["details"]


def test_login_gives_access_to_profile(client, user):
    tokens = login(client)
    headers = {"Authorization": f"Bearer {tokens['access']}"}

    assert client.get(AUTH + "me/", headers=headers).json()["email"] == user.email


def test_wrong_password(client, user):
    response = client.post(AUTH + "login/", {"email": user.email, "password": "wrong"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "no_active_account"


def test_profile_needs_token(client):
    assert client.get(AUTH + "me/").status_code == 401


def test_refresh_token_works_once(client, user):
    refresh = login(client)["refresh"]

    assert client.post(AUTH + "refresh/", {"refresh": refresh}).status_code == 200
    assert client.post(AUTH + "refresh/", {"refresh": refresh}).status_code == 401


def test_logout_blacklists_refresh_token(client, api, user):
    refresh = login(client)["refresh"]

    assert api.post(AUTH + "logout/", {"refresh": refresh}).status_code == 204
    assert client.post(AUTH + "refresh/", {"refresh": refresh}).status_code == 401


def test_cannot_log_out_someone_else(client, other_api, user):
    refresh = login(client)["refresh"]

    assert other_api.post(AUTH + "logout/", {"refresh": refresh}).status_code == 400
    assert client.post(AUTH + "refresh/", {"refresh": refresh}).status_code == 200


def test_login_attempts_are_limited(client, user):
    data = {"email": user.email, "password": "wrong"}
    codes = [client.post(AUTH + "login/", data).status_code for _ in range(21)]

    assert codes[-1] == 429


def test_two_people_register_the_same_email_at_once(client, user, monkeypatch):
    # Skip the serializer's check, as if the other account was saved just after it ran.
    monkeypatch.setattr(RegisterSerializer, "validate_email", lambda self, value: value.lower())
    response = client.post(AUTH + "register/", {"email": user.email, "password": PASSWORD})

    assert response.status_code == 400
    assert "email" in response.json()["error"]["details"]
