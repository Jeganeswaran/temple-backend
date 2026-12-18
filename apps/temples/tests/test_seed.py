from io import StringIO

import pytest
from django.core.management import call_command

from apps.festivals.models import Festival
from apps.temples.models import Region, Temple, TempleGroup

pytestmark = pytest.mark.django_db


def test_seed_catalog_is_complete_and_idempotent():
    for _ in range(2):
        call_command("seed_catalog", "--skip-index", stdout=StringIO())
    assert Temple.objects.count() == 18
    assert TempleGroup.objects.count() == 10
    assert Festival.objects.count() == 4
    tirupati = Temple.objects.get(slug="tirupati")
    assert [(w.opens_at, w.closes_at) for w in tirupati.opening_windows.all()] == [("03:00", "24:00"), ("00:00", "01:00")]
    assert tirupati.name["te"]
    assert Region.objects.get(code="south").representative_temple.slug == "meenakshi"
    assert set(TempleGroup.objects.get(slug="jyotirlinga").members.values_list("slug", flat=True)) == {"kashi", "somnath"}
    arupadai = TempleGroup.objects.get(slug="arupadai")
    assert list(arupadai.members.order_by("sort_order").values_list("slug", flat=True)) == [
        "thiruparankundram",
        "tiruchendur",
        "palani",
        "swamimalai",
        "tiruttani",
        "pazhamudircholai",
    ]
    assert all(t.cover_image.startswith("https://upload.wikimedia.org/") for t in arupadai.members.exclude(slug="palani"))
    assert Temple.objects.filter(deity__code="Murugan").count() == 10
