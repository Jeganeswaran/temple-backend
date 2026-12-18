import pytest

from apps.temples.serializers.temple import TempleWriteSerializer

from .factories import ArchitectureStyleFactory, DeityFactory, RegionFactory, TempleFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def payload(db):
    DeityFactory(code="Shiva")
    RegionFactory(code="south")
    ArchitectureStyleFactory(code="dravidian")
    return {
        "slug": "new-temple",
        "name": {"en": "New Temple", "ta": "புதிய கோயில்"},
        "location": {"en": "Madurai, Tamil Nadu"},
        "description": {"en": "A new listing."},
        "history": {"en": "Built recently."},
        "deity": "Shiva",
        "region": "south",
        "architecture": "dravidian",
        "coordinates": {"lat": 9.9195, "lng": 78.1193},
        "era": {"kind": "dated", "year": 1600, "circa": True},
        "best_months": [10, 3],
        "tint": ["#F9C46B", "#D9631E"],
        "open_hours": [["05:00", "12:30"], ["16:00", "22:00"]],
        "schedule": [{"event": "open", "time": "05:00"}],
    }


def test_valid_payload(payload):
    serializer = TempleWriteSerializer(data=payload)
    assert serializer.is_valid(), serializer.errors


@pytest.mark.parametrize(
    "change, field",
    [
        ({"era": {"kind": "dated"}}, "era"),
        ({"open_hours": [["12:00", "09:00"]]}, "open_hours"),
        ({"open_hours": [["05:00", "12:00"], ["11:00", "14:00"]]}, "open_hours"),
        ({"open_hours": [["25:00", "26:00"]]}, "open_hours"),
        ({"tint": ["orange", "#D9631E"]}, "tint"),
        ({"best_months": [0, 3]}, "best_months"),
        ({"name": {"hi": "नया"}}, "name"),
        ({"deity": "Zeus"}, "deity"),
        ({"coordinates": {"lat": 120, "lng": 10}}, "coordinates"),
        ({"schedule": [{"event": "party", "time": "now"}]}, "schedule"),
    ],
)
def test_invalid_payloads(payload, change, field):
    serializer = TempleWriteSerializer(data={**payload, **change})
    assert not serializer.is_valid()
    assert field in serializer.errors


def test_slug_must_be_unique(payload):
    TempleFactory(slug="new-temple")
    serializer = TempleWriteSerializer(data=payload)
    assert not serializer.is_valid()
    assert "slug" in serializer.errors


def test_update_may_keep_own_slug(payload):
    temple = TempleFactory(slug="new-temple")
    serializer = TempleWriteSerializer(temple, data={"slug": "new-temple"}, partial=True)
    assert serializer.is_valid(), serializer.errors


def test_ancient_era_drops_year(payload):
    serializer = TempleWriteSerializer(data={**payload, "era": {"kind": "ancient", "year": 5, "circa": True}})
    assert serializer.is_valid()
    assert serializer.validated_data["era"] == {"kind": "ancient", "year": None, "circa": False}
