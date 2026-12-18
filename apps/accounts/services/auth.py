"""Account lifecycle: registration, activation, logout and password management."""

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import status
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.common.exceptions import BusinessError

from ..models import User
from ..selectors import get_active_user_by_email, get_user_by_email, get_user_by_id
from ..tokens import activation_token_generator, decode_uid, password_reset_token_generator
from .emails import send_activation_email, send_password_reset_email

INVALID_LINK = "This link is invalid or has expired."


@transaction.atomic
def register_user(*, email: str, password: str, full_name: str = "", preferred_language: str = "en") -> User:
    if get_user_by_email(email):
        raise BusinessError(
            "An account with this email already exists.", code="email_taken", status_code=status.HTTP_409_CONFLICT
        )
    user = User(email=email.strip().lower(), full_name=full_name.strip(), preferred_language=preferred_language)
    validate_password(password, user)
    user.set_password(password)
    user.save()
    send_activation_email(user)
    return user


def resend_activation(*, email: str) -> None:
    """Silent when the address is unknown or already active, so accounts cannot be enumerated."""
    user = get_user_by_email(email)
    if user and not user.is_active and user.has_usable_password():
        send_activation_email(user)


def _user_from_link(uidb64: str, token: str, generator) -> User:
    user = get_user_by_id(decode_uid(uidb64))
    if user is None or not generator.check_token(user, token):
        raise BusinessError(INVALID_LINK, code="invalid_token")
    return user


def activate_user(*, uid: str, token: str) -> User:
    user = _user_from_link(uid, token, activation_token_generator)
    user.is_active = True
    user.save(update_fields=["is_active", "updated_at"])
    return user


def logout(*, refresh_token: str) -> None:
    try:
        RefreshToken(refresh_token).blacklist()
    except TokenError as exc:
        raise BusinessError("Token is invalid or already revoked.", code="token_not_valid") from exc


def revoke_all_refresh_tokens(user: User) -> None:
    """Sign the user out everywhere (access tokens still expire on their own shortly)."""
    tokens = OutstandingToken.objects.filter(user=user).exclude(blacklistedtoken__isnull=False)
    BlacklistedToken.objects.bulk_create([BlacklistedToken(token=token) for token in tokens], ignore_conflicts=True)


@transaction.atomic
def change_password(*, user: User, current_password: str, new_password: str) -> None:
    if not user.check_password(current_password):
        raise BusinessError("Your current password is incorrect.", code="wrong_password")
    validate_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_all_refresh_tokens(user)


def request_password_reset(*, email: str) -> None:
    """Silent for unknown addresses, so accounts cannot be enumerated."""
    user = get_active_user_by_email(email)
    if user and user.has_usable_password():
        send_password_reset_email(user)


@transaction.atomic
def reset_password(*, uid: str, token: str, new_password: str) -> None:
    user = _user_from_link(uid, token, password_reset_token_generator)
    validate_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_all_refresh_tokens(user)
