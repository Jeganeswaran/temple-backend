"""Transactional emails. Links point at the frontend, which posts the uid/token back to the API."""

from urllib.parse import urlencode

from django.conf import settings
from django.db import transaction

from ..models import User
from ..tasks import send_email
from ..tokens import activation_token_generator, encode_uid, password_reset_token_generator


def _frontend_link(path: str, user: User, token: str) -> str:
    query = urlencode({"uid": encode_uid(user), "token": token})
    return f"{settings.FRONTEND_URL}/{user.preferred_language}{path}?{query}"


def _enqueue(subject: str, body: str, recipient: str) -> None:
    # Send only once the surrounding transaction (e.g. user creation) has committed.
    transaction.on_commit(lambda: send_email.enqueue(subject, body, recipient))


def send_activation_email(user: User) -> None:
    link = _frontend_link(settings.FRONTEND_ACTIVATION_PATH, user, activation_token_generator.make_token(user))
    _enqueue(
        "Activate your OurTemples account",
        f"Namaste{(' ' + user.full_name) if user.full_name else ''},\n\n"
        f"Confirm your email address to activate your account:\n{link}\n\n"
        "If you did not create an account, you can ignore this email.",
        user.email,
    )


def send_password_reset_email(user: User) -> None:
    link = _frontend_link(settings.FRONTEND_PASSWORD_RESET_PATH, user, password_reset_token_generator.make_token(user))
    _enqueue(
        "Reset your OurTemples password",
        f"We received a request to reset your password. Choose a new one here:\n{link}\n\n"
        "If you did not ask for this, you can ignore this email — your password will not change.",
        user.email,
    )
