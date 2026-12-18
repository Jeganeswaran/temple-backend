import pytest
from django.urls import reverse

from apps.favorites.models import Favorite
from apps.temples.tests.factories import TempleFactory

pytestmark = pytest.mark.django_db
LIST = reverse("v1:favorite-list")


def detail(slug):
    return reverse("v1:favorite-detail", kwargs={"temple_slug": slug})


@pytest.fixture
def temples(db):
    return TempleFactory(slug="kashi"), TempleFactory(slug="tirupati"), TempleFactory(slug="hidden", is_published=False)


def test_requires_authentication(api_client):
    assert api_client.get(LIST).status_code == 401
    assert api_client.post(LIST, {"temple": "kashi"}).status_code == 401


def test_add_is_idempotent(user_client, user, temples):
    first = user_client.post(LIST, {"temple": "kashi"})
    assert first.status_code == 201
    assert first.json()["data"]["temple"]["slug"] == "kashi"
    assert user_client.post(LIST, {"temple": "kashi"}).status_code == 200
    assert Favorite.objects.filter(user=user).count() == 1


@pytest.mark.parametrize("slug", ["atlantis", "hidden"])
def test_cannot_favourite_missing_or_unpublished(user_client, temples, slug):
    assert user_client.post(LIST, {"temple": slug}).status_code == 404


def test_list_is_per_user_and_newest_first(user_client, other_user, temples):
    user_client.post(LIST, {"temple": "kashi"})
    user_client.post(LIST, {"temple": "tirupati"})
    Favorite.objects.create(user=other_user, temple=temples[0])
    body = user_client.get(LIST).json()
    assert [f["temple"]["slug"] for f in body["data"]] == ["tirupati", "kashi"]
    assert body["meta"]["pagination"]["total_items"] == 2


def test_remove_is_idempotent(user_client, user, temples):
    user_client.post(LIST, {"temple": "kashi"})
    assert user_client.delete(detail("kashi")).status_code == 204
    assert user_client.delete(detail("kashi")).status_code == 204
    assert not Favorite.objects.filter(user=user).exists()
