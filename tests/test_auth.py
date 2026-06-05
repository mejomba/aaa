"""End-to-end tests for the ``aaa`` authentication flows.

These exercise the public HTTP API (registration, login, OTP, password reset,
profile, logout) plus the model/manager invariants. They run against the
in-memory SQLite + LocMem cache configured in ``tests/settings.py``.
"""

from __future__ import annotations

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from aaa.otp import otp_service

User = get_user_model()


@pytest.fixture
def client() -> APIClient:
    """A fresh DRF test client per test."""
    return APIClient()


# ---------------------------------------------------------------------------
# Model / manager
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_create_user_requires_identifier():
    """Creating a user with neither email nor phone must fail."""
    with pytest.raises(ValueError):
        User.objects.create_user(password="x")


@pytest.mark.django_db
def test_create_user_with_email():
    """A user can be created with just an email and a password."""
    user = User.objects.create_user(email="A@Example.com", password="pass12345")
    assert user.email == "a@example.com"  # normalised to lower case
    assert user.check_password("pass12345")
    assert user.is_active


@pytest.mark.django_db
def test_create_superuser():
    """Superusers get staff/superuser/verified flags set."""
    admin = User.objects.create_superuser(email="admin@example.com", password="pass12345")
    assert admin.is_staff and admin.is_superuser and admin.is_verified


# ---------------------------------------------------------------------------
# Registration & login
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_register_with_email_returns_tokens(client):
    """Registering returns the user and a JWT token pair."""
    resp = client.post(
        reverse("aaa:register"),
        {"email": "new@example.com", "password": "StrongPass123"},
        format="json",
    )
    assert resp.status_code == 201, resp.content
    assert "tokens" in resp.data
    assert resp.data["user"]["email"] == "new@example.com"


@pytest.mark.django_db
def test_register_with_phone(client):
    """Registration also works with a phone number instead of email."""
    resp = client.post(
        reverse("aaa:register"),
        {"phone_number": "+14155552671", "password": "StrongPass123"},
        format="json",
    )
    assert resp.status_code == 201, resp.content
    assert resp.data["user"]["phone_number"] == "+14155552671"


@pytest.mark.django_db
def test_register_rejects_duplicate_email(client):
    """A second registration with the same email is rejected."""
    User.objects.create_user(email="dupe@example.com", password="StrongPass123")
    resp = client.post(
        reverse("aaa:register"),
        {"email": "dupe@example.com", "password": "StrongPass123"},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_login_with_email(client):
    """Login by email returns tokens."""
    User.objects.create_user(email="login@example.com", password="StrongPass123")
    resp = client.post(
        reverse("aaa:login"),
        {"identifier": "login@example.com", "password": "StrongPass123"},
        format="json",
    )
    assert resp.status_code == 200, resp.content
    assert "access" in resp.data["tokens"]


@pytest.mark.django_db
def test_login_with_phone(client):
    """The single ``identifier`` field also accepts a phone number."""
    User.objects.create_user(phone_number="+14155552671", password="StrongPass123")
    resp = client.post(
        reverse("aaa:login"),
        {"identifier": "+14155552671", "password": "StrongPass123"},
        format="json",
    )
    assert resp.status_code == 200, resp.content


@pytest.mark.django_db
def test_login_wrong_password(client):
    """Bad credentials yield a 400 validation error."""
    User.objects.create_user(email="login@example.com", password="StrongPass123")
    resp = client.post(
        reverse("aaa:login"),
        {"identifier": "login@example.com", "password": "wrong"},
        format="json",
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# OTP (passwordless) flow
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_otp_login_creates_and_authenticates_user(client, settings):
    """Verifying a login OTP provisions a new user and returns tokens."""
    # Request an OTP; capture the code via the (overridden) sender.
    sent = {}
    settings.AAA = {"OTP_SENDER": "tests.test_auth._capture_sender"}
    _CAPTURED.clear()

    client.post(
        reverse("aaa:otp_request"),
        {"destination": "otp@example.com", "purpose": "login"},
        format="json",
    )
    code = _CAPTURED["code"]

    resp = client.post(
        reverse("aaa:otp_verify"),
        {"destination": "otp@example.com", "code": code, "purpose": "login"},
        format="json",
    )
    assert resp.status_code == 200, resp.content
    assert "tokens" in resp.data
    assert User.objects.filter(email="otp@example.com", is_email_verified=True).exists()


@pytest.mark.django_db
def test_otp_verify_rejects_bad_code(client):
    """An incorrect OTP code is rejected."""
    otp_service.send("bad@example.com", purpose="login")
    resp = client.post(
        reverse("aaa:otp_verify"),
        {"destination": "bad@example.com", "code": "000000", "purpose": "login"},
        format="json",
    )
    # Either invalid-code (400). (The real code is random, "000000" almost never matches.)
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Profile, password change & logout
# ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_me_endpoint_requires_auth(client):
    """The profile endpoint rejects anonymous callers."""
    assert client.get(reverse("aaa:me")).status_code == 401


@pytest.mark.django_db
def test_password_change_flow(client):
    """An authenticated user can change their password and re-login with it."""
    user = User.objects.create_user(email="pw@example.com", password="OldPass123")
    client.force_authenticate(user=user)

    resp = client.post(
        reverse("aaa:password_change"),
        {"old_password": "OldPass123", "new_password": "BrandNewPass456"},
        format="json",
    )
    assert resp.status_code == 200, resp.content

    user.refresh_from_db()
    assert user.check_password("BrandNewPass456")


@pytest.mark.django_db
def test_logout_blacklists_refresh_token(client):
    """Logging out blacklists the refresh token so it can't be reused."""
    user = User.objects.create_user(email="out@example.com", password="StrongPass123")
    login = client.post(
        reverse("aaa:login"),
        {"identifier": "out@example.com", "password": "StrongPass123"},
        format="json",
    )
    refresh = login.data["tokens"]["refresh"]

    client.force_authenticate(user=user)
    resp = client.post(reverse("aaa:logout"), {"refresh": refresh}, format="json")
    assert resp.status_code == 204

    # The blacklisted refresh token can no longer mint access tokens.
    refresh_resp = client.post(
        reverse("aaa:token_refresh"), {"refresh": refresh}, format="json"
    )
    assert refresh_resp.status_code == 401


# ---------------------------------------------------------------------------
# Helpers used by the OTP capture test above.
# ---------------------------------------------------------------------------
_CAPTURED: dict = {}


def _capture_sender(destination, code, channel):
    """Test OTP sender that records the generated code instead of sending it."""
    _CAPTURED["destination"] = destination
    _CAPTURED["code"] = code
    _CAPTURED["channel"] = channel
