"""
End-to-end tests against a real Elasticsearch (run locally against a live cluster or in CI).
Skipped automatically when no cluster is reachable at ELASTICSEARCH_URL.
"""

import pytest

from apps.search import indexing
from apps.search.client import get_client, ping, temples_alias
from apps.search.queries import TempleSearchParams
from apps.search.services import search_temples, suggest_temples

pytestmark = [
    pytest.mark.elasticsearch,
    pytest.mark.django_db,
    pytest.mark.skipif(not ping(), reason="Elasticsearch is not reachable"),
]


@pytest.fixture
def index(catalog):
    indexing.rebuild_index()
    yield
    for name in get_client().indices.get_alias(name=temples_alias()):
        get_client().indices.delete(index=name)


def slugs(params: TempleSearchParams) -> list[str]:
    page = search_temples(params)
    assert page.backend == "elasticsearch"
    return [t.slug for t in page.temples]


@pytest.mark.parametrize(
    "query, expected",
    [
        ("kashi", "kashi"),
        ("kashee vishwanath", "kashi"),  # typo tolerance
        ("काशी", "kashi"),  # Hindi
        ("தஞ்சை", "brihadeeswarar"),  # Tamil
        ("tiru", "tirupati"),  # prefix
        ("jyotirlinga", "kashi"),  # group name
    ],
)
def test_multilingual_fuzzy_search(index, query, expected):
    assert slugs(TempleSearchParams(query=query))[0] == expected


def test_filters_and_unpublished_excluded(index):
    assert slugs(TempleSearchParams(deity="Shiva")) == ["kashi", "brihadeeswarar"]
    assert "draft-temple" not in slugs(TempleSearchParams())


def test_geo_radius_and_distance_sort(index):
    assert slugs(TempleSearchParams(lat=13.68, lng=79.34, radius_km=400)) == ["tirupati", "brihadeeswarar"]


def test_suggestions(index):
    suggestions, backend = suggest_temples("kash")
    assert backend == "elasticsearch" and suggestions[0]["slug"] == "kashi"
