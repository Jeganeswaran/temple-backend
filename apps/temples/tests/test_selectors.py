import pytest

from apps.temples.selectors.temples import (
    annotate_distance,
    apply_text_search,
    get_nearest_temples,
    get_temples_in_order,
    temple_queryset,
)

pytestmark = pytest.mark.django_db


def test_public_queryset_hides_unpublished(catalog):
    assert "draft-temple" not in temple_queryset().values_list("slug", flat=True)
    assert "draft-temple" in temple_queryset(include_unpublished=True).values_list("slug", flat=True)


@pytest.mark.parametrize(
    "query, expected",
    [
        ("kashi", {"kashi"}),
        ("काशी", {"kashi"}),  # Hindi name
        ("शिव", {"kashi", "brihadeeswarar"}),  # Hindi deity label
        ("TIRUPATI", {"tirupati"}),  # tag, case-insensitive
        ("south india", {"brihadeeswarar", "tirupati"}),  # region label
        ("nowhere", set()),
    ],
)
def test_text_search_across_locales(catalog, query, expected):
    assert set(apply_text_search(temple_queryset(), query).values_list("slug", flat=True)) == expected


def test_distance_annotation_is_accurate(catalog):
    # Tirupati -> Thanjavur is ~325 km great-circle.
    temple = annotate_distance(temple_queryset(), lat=13.6833, lng=79.3472).get(slug="brihadeeswarar")
    assert temple.distance_km == pytest.approx(323.4, abs=2)


def test_nearest_temples_ordering_and_exclusion(catalog):
    tirupati = catalog["tirupati"]
    nearest = get_nearest_temples(lat=13.6833, lng=79.3472, limit=5, exclude_id=tirupati.pk)
    assert [t.slug for t in nearest] == ["brihadeeswarar", "kashi"]
    assert get_nearest_temples(lat=13.6833, lng=79.3472, limit=5, max_km=400)[0].slug == "tirupati"


def test_temples_in_order_preserves_order_and_skips_unknown(catalog):
    ids = [catalog["kashi"].pk, "00000000-0000-0000-0000-000000000000", catalog["tirupati"].pk]
    assert [t.slug for t in get_temples_in_order(ids)] == ["kashi", "tirupati"]
