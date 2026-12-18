import pytest

from apps.accounts.models import User, UserRole

pytestmark = pytest.mark.django_db


def test_create_user_normalizes_email_and_defaults():
    user = User.objects.create_user("Devotee@Example.COM", "pw-Sacred-2026")
    assert user.email == "devotee@example.com"
    assert user.role == UserRole.MEMBER
    assert user.is_active is False  # must verify email first
    assert user.check_password("pw-Sacred-2026")
    assert not user.is_moderator


def test_create_superuser_is_admin_and_active():
    admin = User.objects.create_superuser("root@example.com", "pw-Sacred-2026")
    assert admin.is_active and admin.is_staff and admin.is_superuser
    assert admin.role == UserRole.ADMIN
    assert admin.is_moderator


def test_natural_key_lookup_is_case_insensitive():
    User.objects.create_user("case@example.com", "pw")
    assert User.objects.get_by_natural_key("CASE@example.com").email == "case@example.com"


def test_moderator_role_grants_moderation():
    assert User(role=UserRole.MODERATOR).is_moderator
