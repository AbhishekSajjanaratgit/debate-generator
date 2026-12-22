import pytest
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError

User = get_user_model()
pytestmark = pytest.mark.django_db


def test_password_is_hashed():
    user = User.objects.create_user("asha@example.com", "correct-horse-9")

    assert user.password != "correct-horse-9"
    assert user.check_password("correct-horse-9")


def test_email_is_saved_in_lowercase():
    user = User.objects.create_user("Asha@Example.com", "correct-horse-9")

    assert user.email == "asha@example.com"


def test_same_email_in_another_case_is_rejected():
    User.objects.create_user("asha@example.com", "correct-horse-9")

    with pytest.raises(IntegrityError):
        User.objects.create_user("ASHA@example.com", "correct-horse-9")


def test_database_rejects_uppercase_email():
    user = User.objects.create_user("asha@example.com", "correct-horse-9")

    with pytest.raises(IntegrityError):
        User.objects.filter(pk=user.pk).update(email="Asha@example.com")


def test_login_ignores_email_case():
    user = User.objects.create_user("asha@example.com", "correct-horse-9")

    assert authenticate(username="ASHA@example.com", password="correct-horse-9") == user
    assert authenticate(username="asha@example.com", password="wrong") is None


def test_email_is_required():
    with pytest.raises(ValueError):
        User.objects.create_user("", "correct-horse-9")
