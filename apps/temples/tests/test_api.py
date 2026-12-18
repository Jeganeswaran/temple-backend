import pytest
from django.urls import reverse

from apps.temples.models import Temple

pytestmark = pytest.mark.django_db
LIST = reverse("v1:temple-list")


def detail(slug):
    return reverse("v1:temple-detail", kwargs={"slug": slug})


def slugs(response):
    return [t["slug"] for t in response.json()["data"]]


class TestRead:
    def test_list_is_public_paginated_and_ordered(self, api_client, catalog):
        response = api_client.get(LIST)
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert slugs(response) == ["tirupati", "kashi", "brihadeeswarar"]
        assert body["meta"]["pagination"]["total_items"] == 3

    def test_list_card_shape(self, api_client, catalog):
        card = api_client.get(LIST).json()["data"][0]
        assert card["coordinates"] == {"lat": 13.6833, "lng": 79.3472}
        assert card["tint"] == ["#F9C46B", "#D9631E"]
        assert card["open_hours"] == [["06:00", "12:00"], ["16:00", "21:00"]]
        assert card["deity"] == "Vishnu" and card["region"] == "south"
        assert "history" not in card

    def test_list_query_count_is_constant(self, api_client, catalog, django_assert_max_num_queries):
        with django_assert_max_num_queries(3):  # count + page + opening windows
            api_client.get(LIST)

    @pytest.mark.parametrize(
        "params, expected",
        [
            ({"deity": "Shiva"}, ["kashi", "brihadeeswarar"]),
            ({"region": "south"}, ["tirupati", "brihadeeswarar"]),
            ({"group": "jyotirlinga"}, ["kashi"]),
            ({"q": "विश्वनाथ"}, ["kashi"]),
            ({"deity": "Shiva", "region": "south"}, ["brihadeeswarar"]),
            ({"ordering": "-name__en"}, ["tirupati", "kashi", "brihadeeswarar"]),
            ({"ordering": "slug"}, ["brihadeeswarar", "kashi", "tirupati"]),
        ],
    )
    def test_filters(self, api_client, catalog, params, expected):
        assert slugs(api_client.get(LIST, params)) == expected

    def test_unpublished_hidden_from_public_but_visible_to_moderators(self, api_client, moderator_client, catalog):
        assert "draft-temple" not in slugs(api_client.get(LIST))
        assert api_client.get(detail("draft-temple")).status_code == 404
        assert "draft-temple" in slugs(moderator_client.get(LIST))
        assert moderator_client.get(detail("draft-temple")).status_code == 200

    def test_detail_shape(self, api_client, catalog):
        data = api_client.get(detail("kashi")).json()["data"]
        assert data["era"] == {"kind": "dated", "year": 1780, "circa": False}
        assert data["best_months"] == [10, 3]
        assert data["schedule"] == [{"event": "open", "time": "06:00"}, {"event": "close", "time": "21:00"}]
        assert data["groups"] == ["jyotirlinga"]
        assert data["festivals"] == {"en": ["Brahmotsavam"]}

    def test_missing_temple_returns_error_envelope(self, api_client, catalog):
        response = api_client.get(detail("atlantis"))
        assert response.status_code == 404
        assert response.json() == {"success": False, "message": "Not found.", "code": "not_found", "errors": {}}

    def test_nearby_excludes_the_temple(self, api_client, catalog):
        response = api_client.get(reverse("v1:temple-nearby", kwargs={"slug": "tirupati"}), {"limit": 1})
        assert [(t["slug"], round(t["distance_km"])) for t in response.json()["data"]] == [("brihadeeswarar", 323)]

    def test_near_point(self, api_client, catalog):
        response = api_client.get(reverse("v1:temple-near"), {"lat": 25.3, "lng": 83.0, "limit": 2})
        assert slugs(response) == ["kashi", "tirupati"]

    @pytest.mark.parametrize("params", [{}, {"lat": 100, "lng": 0}, {"lat": 10, "lng": 10, "limit": 500}])
    def test_near_validates_params(self, api_client, params):
        assert api_client.get(reverse("v1:temple-near"), params).status_code == 400


@pytest.fixture
def new_temple():
    return {
        "slug": "meenakshi",
        "name": {"en": "Meenakshi Amman Temple", "ta": "மீனாட்சி அம்மன் கோயில்"},
        "location": {"en": "Madurai, Tamil Nadu"},
        "description": {"en": "Twin temple of Meenakshi and Sundareswarar."},
        "history": {"en": "Rebuilt by the Nayaks."},
        "deity": "Shiva",
        "region": "south",
        "architecture": "dravidian",
        "coordinates": {"lat": 9.9195, "lng": 78.1193},
        "era": {"kind": "dated", "year": 1600, "circa": True},
        "best_months": [10, 3],
        "tint": ["#F5993F", "#8C2230"],
        "open_hours": [["05:00", "12:30"], ["16:00", "22:00"]],
        "schedule": [{"event": "open", "time": "05:00"}, {"event": "close", "time": "22:00"}],
    }


class TestWrite:
    def test_anonymous_cannot_create(self, api_client, catalog, new_temple):
        assert api_client.post(LIST, new_temple, format="json").status_code == 401

    def test_member_cannot_create(self, user_client, catalog, new_temple):
        response = user_client.post(LIST, new_temple, format="json")
        assert response.status_code == 403
        assert response.json()["code"] == "permission_denied"

    def test_moderator_creates_temple_with_lists(self, moderator_client, catalog, new_temple):
        response = moderator_client.post(LIST, new_temple, format="json")
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        assert data["slug"] == "meenakshi"
        assert data["open_hours"] == [["05:00", "12:30"], ["16:00", "22:00"]]
        assert data["coordinates"] == {"lat": 9.9195, "lng": 78.1193}
        assert Temple.objects.get(slug="meenakshi").schedule_entries.count() == 2

    def test_patch_replaces_only_given_lists(self, moderator_client, catalog):
        response = moderator_client.patch(
            detail("kashi"), {"open_hours": [["03:00", "23:00"]], "website": "https://shrikashivishwanath.org"}, format="json"
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["open_hours"] == [["03:00", "23:00"]]
        assert len(data["schedule"]) == 2  # untouched
        assert data["website"] == "https://shrikashivishwanath.org"

    def test_put_requires_full_payload(self, moderator_client, catalog):
        response = moderator_client.put(detail("kashi"), {"website": "https://example.com"}, format="json")
        assert response.status_code == 400
        assert "name" in response.json()["errors"]

    def test_put_replaces(self, moderator_client, catalog, new_temple):
        response = moderator_client.put(detail("kashi"), {**new_temple, "slug": "kashi"}, format="json")
        assert response.status_code == 200
        assert response.json()["data"]["name"]["en"] == "Meenakshi Amman Temple"

    def test_delete(self, moderator_client, catalog):
        assert moderator_client.delete(detail("kashi")).status_code == 204
        assert not Temple.objects.filter(slug="kashi").exists()

    def test_member_cannot_delete(self, user_client, catalog):
        assert user_client.delete(detail("kashi")).status_code == 403
