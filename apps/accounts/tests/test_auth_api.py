import re

import pytest
from django.core import mail
from django.urls import reverse
from rest_framework.throttling import SimpleRateThrottle

from apps.accounts.models import User

from .factories import DEFAULT_PASSWORD, UserFactory

pytestmark = pytest.mark.django_db
NEW_PASSWORD = "Another-Lotus-2027!"


def url(name):
    return reverse(f"v1:{name}")


def _uid_token_from_last_email():
    body = mail.outbox[-1].body
    return dict(re.findall(r"(uid|token)=([^&\s]+)", body))


def _login(client, email, password=DEFAULT_PASSWORD):
    return client.post(url("auth-login"), {"email": email, "password": password})


class TestRegistration:
    def test_register_creates_inactive_user_and_emails_activation_link(self, api_client, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(
                url("auth-register"), {"email": "New@Example.com", "password": DEFAULT_PASSWORD, "full_name": "Asha"}
            )
        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        assert body["data"]["email"] == "new@example.com"
        assert "password" not in body["data"]
        assert User.objects.get(email="new@example.com").is_active is False
        assert len(mail.outbox) == 1 and "/en/activate?uid=" in mail.outbox[0].body

    def test_duplicate_email_conflicts(self, api_client, user):
        response = api_client.post(url("auth-register"), {"email": user.email.upper(), "password": DEFAULT_PASSWORD})
        assert response.status_code == 409
        assert response.json()["code"] == "email_taken"

    @pytest.mark.parametrize(
        "payload, field",
        [
            ({"email": "not-an-email", "password": DEFAULT_PASSWORD}, "email"),
            ({"email": "a@example.com", "password": "short"}, "password"),
        ],
    )
    def test_invalid_input_returns_validation_envelope(self, api_client, payload, field):
        response = api_client.post(url("auth-register"), payload)
        assert response.status_code == 400
        body = response.json()
        assert body == {"success": False, "message": "Validation failed.", "code": "validation_error", "errors": body["errors"]}
        assert field in body["errors"]

    def test_common_password_rejected_by_policy(self, api_client):
        response = api_client.post(url("auth-register"), {"email": "a@example.com", "password": "password123"})
        assert response.status_code == 400


class TestActivation:
    def test_activation_link_activates_once(self, api_client, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            api_client.post(url("auth-register"), {"email": "new@example.com", "password": DEFAULT_PASSWORD})
        link = _uid_token_from_last_email()

        assert _login(api_client, "new@example.com").status_code == 401  # inactive
        assert api_client.post(url("auth-activate"), link).status_code == 200
        assert User.objects.get(email="new@example.com").is_active
        assert _login(api_client, "new@example.com").status_code == 200
        # Token is single-use: it is bound to the inactive state.
        assert api_client.post(url("auth-activate"), link).json()["code"] == "invalid_token"

    def test_garbage_token_rejected(self, api_client):
        response = api_client.post(url("auth-activate"), {"uid": "zzz", "token": "nope"})
        assert response.status_code == 400
        assert response.json()["code"] == "invalid_token"

    def test_resend_is_silent_for_unknown_email(self, api_client):
        response = api_client.post(url("auth-activate-resend"), {"email": "ghost@example.com"})
        assert response.status_code == 200
        assert mail.outbox == []


class TestTokens:
    def test_login_is_case_insensitive_and_returns_pair(self, api_client, user):
        response = _login(api_client, user.email.upper())
        assert response.status_code == 200
        assert set(response.json()["data"]) == {"access", "refresh"}

    def test_wrong_password(self, api_client, user):
        response = _login(api_client, user.email, "wrong-password")
        assert response.status_code == 401
        assert response.json()["success"] is False

    def test_refresh_rotates_and_revokes_old_token(self, api_client, user):
        refresh = _login(api_client, user.email).json()["data"]["refresh"]
        rotated = api_client.post(url("auth-token-refresh"), {"refresh": refresh})
        assert rotated.status_code == 200
        assert rotated.json()["data"]["refresh"] != refresh
        assert api_client.post(url("auth-token-refresh"), {"refresh": refresh}).status_code == 401

    def test_access_token_authenticates(self, api_client, user):
        access = _login(api_client, user.email).json()["data"]["access"]
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        assert api_client.get(url("accounts-me")).json()["data"]["email"] == user.email

    def test_logout_blacklists_refresh_token(self, api_client, user):
        tokens = _login(api_client, user.email).json()["data"]
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        assert api_client.post(url("auth-logout"), {"refresh": tokens["refresh"]}).status_code == 200
        assert api_client.post(url("auth-token-refresh"), {"refresh": tokens["refresh"]}).status_code == 401
        assert api_client.post(url("auth-logout"), {"refresh": tokens["refresh"]}).status_code == 400

    def test_logout_requires_authentication(self, api_client):
        response = api_client.post(url("auth-logout"), {"refresh": "x"})
        assert response.status_code == 401
        assert response.json()["code"] == "not_authenticated"

    def test_login_is_throttled(self, api_client, user, monkeypatch):
        monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "auth", "2/min")
        for _ in range(2):
            _login(api_client, user.email, "wrong")
        response = _login(api_client, user.email)
        assert response.status_code == 429
        assert response.json()["code"] == "throttled"
        assert "Retry-After" in response.headers


class TestPasswords:
    def test_change_password_revokes_existing_refresh_tokens(self, api_client, user):
        tokens = _login(api_client, user.email).json()["data"]
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = api_client.post(
            url("auth-password-change"), {"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD}
        )
        assert response.status_code == 200
        assert api_client.post(url("auth-token-refresh"), {"refresh": tokens["refresh"]}).status_code == 401
        api_client.credentials()
        assert _login(api_client, user.email, NEW_PASSWORD).status_code == 200

    def test_change_password_requires_current_password(self, user_client):
        response = user_client.post(url("auth-password-change"), {"current_password": "nope", "new_password": NEW_PASSWORD})
        assert response.status_code == 400
        assert response.json()["code"] == "wrong_password"

    def test_reset_flow(self, api_client, user, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            assert api_client.post(url("auth-password-reset"), {"email": user.email}).status_code == 200
        link = _uid_token_from_last_email()
        response = api_client.post(url("auth-password-reset-confirm"), {**link, "new_password": NEW_PASSWORD})
        assert response.status_code == 200
        assert _login(api_client, user.email, NEW_PASSWORD).status_code == 200
        # The token is invalidated by the password change.
        reuse = api_client.post(url("auth-password-reset-confirm"), {**link, "new_password": "Yet-Another-Pass-1"})
        assert reuse.status_code == 400

    def test_reset_request_does_not_reveal_unknown_accounts(self, api_client, django_capture_on_commit_callbacks):
        with django_capture_on_commit_callbacks(execute=True):
            response = api_client.post(url("auth-password-reset"), {"email": "ghost@example.com"})
        assert response.status_code == 200
        assert mail.outbox == []

    def test_reset_ignores_inactive_accounts(self, api_client, django_capture_on_commit_callbacks):
        inactive = UserFactory(is_active=False)
        with django_capture_on_commit_callbacks(execute=True):
            api_client.post(url("auth-password-reset"), {"email": inactive.email})
        assert mail.outbox == []
