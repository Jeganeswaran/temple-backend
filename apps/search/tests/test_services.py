from unittest import mock

import pytest
from elastic_transport import ConnectionError as ESConnectionError

from apps.search import services
from apps.search.queries import TempleSearchParams

pytestmark = pytest.mark.django_db


def fake_client(*, hits=None, error=None):
    client = mock.Mock()
    if error:
        client.search.side_effect = error
    else:
        client.search.return_value = {"hits": {"total": {"value": len(hits)}, "hits": hits}}
    return client


def test_results_follow_elasticsearch_order(catalog):
    hits = [{"_id": str(catalog["kashi"].pk)}, {"_id": str(catalog["tirupati"].pk)}]
    with mock.patch.object(services, "get_client", return_value=fake_client(hits=hits)):
        page = services.search_temples(TempleSearchParams(query="temple", lat=13.0, lng=80.0))
    assert page.backend == "elasticsearch" and page.total == 2
    assert [t.slug for t in page.temples] == ["kashi", "tirupati"]
    assert page.temples[1].distance_km == pytest.approx(103.7, abs=0.5)  # annotated from the database


def test_stale_index_entries_are_dropped(catalog):
    hits = [{"_id": str(catalog["hidden"].pk)}, {"_id": str(catalog["kashi"].pk)}]
    with mock.patch.object(services, "get_client", return_value=fake_client(hits=hits)):
        page = services.search_temples(TempleSearchParams())
    assert [t.slug for t in page.temples] == ["kashi"]  # unpublished in DB -> never shown


def test_falls_back_to_database_when_elasticsearch_is_down(catalog, caplog):
    with mock.patch.object(services, "get_client", return_value=fake_client(error=ESConnectionError("refused"))):
        page = services.search_temples(TempleSearchParams(query="शिव", sort="name"))
    assert page.backend == "database"
    assert [t.slug for t in page.temples] == ["brihadeeswarar", "kashi"]
    assert "using database search" in caplog.text


def test_database_fallback_supports_radius_and_distance(catalog):
    with mock.patch.object(services, "get_client", return_value=fake_client(error=ESConnectionError("refused"))):
        page = services.search_temples(TempleSearchParams(lat=13.68, lng=79.34, radius_km=400))
    assert [t.slug for t in page.temples] == ["tirupati", "brihadeeswarar"]


def test_suggest_fallback(catalog):
    with mock.patch.object(services, "get_client", return_value=fake_client(error=ESConnectionError("refused"))):
        suggestions, backend = services.suggest_temples("kash")
    assert backend == "database" and suggestions[0]["slug"] == "kashi"


def test_suggest_from_elasticsearch(catalog):
    hits = [{"_id": "x", "_source": {"slug": "tirupati", "name": {"en": "Sri Venkateswara Temple"}}}]
    with mock.patch.object(services, "get_client", return_value=fake_client(hits=hits)):
        suggestions, backend = services.suggest_temples("tiru")
    assert backend == "elasticsearch" and suggestions == [{"slug": "tirupati", "name": {"en": "Sri Venkateswara Temple"}}]
