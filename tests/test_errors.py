import pytest
from django.urls import path
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.test import APIClient
from rest_framework.views import APIView


class PrivateView(APIView):
    def get(self, request):
        raise AssertionError("An anonymous request must never reach this line.")


class InvalidView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raise ValidationError({"title": ["This field is required."]})


class CrashView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raise RuntimeError("secret internal detail")


urlpatterns = [
    path("private/", PrivateView.as_view()),
    path("invalid/", InvalidView.as_view()),
    path("crash/", CrashView.as_view()),
]
handler404 = "config.exceptions.not_found"
handler500 = "config.exceptions.server_error"

pytestmark = pytest.mark.urls(__name__)


@pytest.fixture
def client():
    return APIClient(raise_request_exception=False)


def test_missing_token(client):
    response = client.get("/private/")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_invalid_token(client):
    response = client.get("/private/", headers={"Authorization": "Bearer nonsense"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "token_not_valid"


def test_validation_error(client):
    response = client.get("/invalid/")

    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "validation_error",
            "message": "Some fields are invalid.",
            "details": {"title": ["This field is required."]},
        }
    }


def test_unknown_url(client):
    response = client.get("/nowhere/")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_crash_hides_internal_details(client):
    response = client.get("/crash/")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "server_error"
    assert "secret" not in response.content.decode()
