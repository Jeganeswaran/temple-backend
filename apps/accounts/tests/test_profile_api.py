import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db
ME = reverse("v1:accounts-me")


def test_me_requires_authentication(api_client):
    assert api_client.get(ME).status_code == 401


def test_get_profile(user_client, user):
    data = user_client.get(ME).json()["data"]
    assert data["email"] == user.email
    assert data["role"] == "member"
    assert "password" not in data and "is_staff" not in data


def test_patch_updates_editable_fields_only(user_client, user):
    response = user_client.patch(ME, {"full_name": "Meera", "preferred_language": "ta", "role": "admin", "email": "x@y.z"})
    assert response.status_code == 200
    user.refresh_from_db()
    assert (user.full_name, user.preferred_language) == ("Meera", "ta")
    assert user.role == "member" and user.email != "x@y.z"


def test_patch_rejects_unknown_language(user_client):
    assert user_client.patch(ME, {"preferred_language": "fr"}).status_code == 400


def test_put_not_allowed(user_client):
    assert user_client.put(ME, {"full_name": "x"}).status_code == 405
