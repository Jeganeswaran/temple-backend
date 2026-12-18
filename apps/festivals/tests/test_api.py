from datetime import date

import pytest
from django.urls import reverse

from apps.festivals import filters, selectors
from apps.festivals.models import Festival
from apps.temples.tests.factories import TempleFactory

pytestmark = pytest.mark.django_db
LIST = reverse("v1:festival-list")
TODAY = date(2026, 6, 1)


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(selectors, "today_ist", lambda: TODAY)
    monkeypatch.setattr(filters, "today_ist", lambda: TODAY)


@pytest.fixture
def calendar(db):
    temple = TempleFactory(slug="jagannath")
    make = lambda d, slug, **kw: Festival.objects.create(date=d, slug=slug, name={"en": slug.title()}, place={"en": "Puri"}, **kw)  # noqa: E731
    return [
        make(date(2026, 1, 14), "sankranti"),
        make(date(2026, 7, 16), "rath-yatra", temple=temple),
        make(date(2026, 6, 1), "today-fest"),
        make(date(2026, 9, 14), "ganesh-chaturthi"),
    ]


def test_upcoming_first_then_past(api_client, calendar):
    data = api_client.get(LIST).json()["data"]
    assert [(f["slug"], f["is_past"]) for f in data] == [
        ("today-fest", False),
        ("rath-yatra", False),
        ("ganesh-chaturthi", False),
        ("sankranti", True),
    ]
    assert data[1]["temple"] == "jagannath"


@pytest.mark.parametrize(
    "params, expected",
    [
        ({"when": "past"}, ["sankranti"]),
        ({"when": "upcoming", "temple": "jagannath"}, ["rath-yatra"]),
        ({"date_from": "2026-07-01", "date_to": "2026-12-31"}, ["rath-yatra", "ganesh-chaturthi"]),
    ],
)
def test_filters(api_client, calendar, params, expected):
    assert [f["slug"] for f in api_client.get(LIST, params).json()["data"]] == expected


def test_invalid_filter_value(api_client, calendar):
    assert api_client.get(LIST, {"when": "someday"}).status_code == 400


def test_next_festival(api_client, calendar):
    assert api_client.get(reverse("v1:festival-next")).json()["data"]["slug"] == "today-fest"


def test_next_festival_when_none(api_client, db):
    response = api_client.get(reverse("v1:festival-next"))
    assert response.status_code == 200 and response.json()["data"] is None


class TestWrite:
    payload = {"date": "2026-10-20", "name": {"en": "Diwali", "hi": "दीपावली"}, "place": {"en": "Everywhere"}}

    def test_member_forbidden(self, user_client):
        assert user_client.post(LIST, self.payload, format="json").status_code == 403

    def test_moderator_creates_with_derived_slug(self, moderator_client):
        response = moderator_client.post(LIST, self.payload, format="json")
        assert response.status_code == 201
        assert response.json()["data"] | {"id": None} == {
            "id": None,
            "slug": "diwali",
            "date": "2026-10-20",
            "name": self.payload["name"],
            "place": {"en": "Everywhere"},
            "temple": None,
            "is_past": False,
        }

    def test_duplicate_date_and_slug_rejected(self, moderator_client):
        moderator_client.post(LIST, self.payload, format="json")
        response = moderator_client.post(LIST, self.payload, format="json")
        assert response.status_code == 400

    def test_moderator_updates(self, moderator_client, calendar):
        url = reverse("v1:festival-detail", kwargs={"pk": calendar[0].pk})
        response = moderator_client.patch(url, {"date": "2026-12-25"}, format="json")
        assert response.status_code == 200 and response.json()["data"]["is_past"] is False
