import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.temples.models import OpeningWindow

from .factories import TempleFactory

pytestmark = pytest.mark.django_db


def test_dated_era_requires_year():
    with pytest.raises(IntegrityError):
        TempleFactory(era_kind="dated", era_year=None)


def test_ancient_era_must_not_have_year():
    with pytest.raises(IntegrityError):
        TempleFactory(era_kind="ancient", era_year=500)


def test_best_months_must_be_calendar_months():
    with pytest.raises(IntegrityError):
        TempleFactory(best_month_from=13)


def test_opening_window_must_open_before_it_closes():
    temple = TempleFactory(open_hours=[])
    with pytest.raises(IntegrityError):
        OpeningWindow.objects.create(temple=temple, opens_at="22:00", closes_at="06:00")


@pytest.mark.parametrize(
    "name, message",
    [({"hi": "शिव"}, "required"), ({"en": "x", "fr": "y"}, "Unsupported"), ({"en": "  "}, "blank"), ("plain", "object")],
)
def test_localized_text_validation(name, message):
    temple = TempleFactory.build(name=name)
    with pytest.raises(ValidationError) as exc:
        temple.clean_fields(exclude=["deity", "region", "architecture"])
    assert message in str(exc.value.message_dict["name"])


def test_string_representation_uses_english_name():
    assert str(TempleFactory(name={"en": "Meenakshi Amman Temple"})) == "Meenakshi Amman Temple"
