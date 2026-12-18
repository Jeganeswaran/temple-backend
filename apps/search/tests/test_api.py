from unittest import mock

import pytest
from django.urls import reverse
from elastic_transport import ConnectionError as ESConnectionError

from apps.search import services

pytestmark = pytest.mark.django_db
SEARCH = reverse("v1:search-temples")
SUGGEST = reverse("v1:search-suggest")


@pytest.fixture
def es_down():
    client = mock.Mock()
    client.search.side_effect = ESConnectionError("refused")
    with mock.patch.object(services, "get_client", return_value=client):
        yield


def test_search_falls_back_and_reports_backend(api_client, catalog, es_down):
    body = api_client.get(SEARCH, {"q": "kashi"}).json()
    assert body["success"] is True
    assert [t["slug"] for t in body["data"]] == ["kashi"]
    assert body["meta"]["backend"] == "database"
    assert body["meta"]["pagination"] == {"page": 1, "page_size": 20, "total_items": 1, "total_pages": 1}


def test_search_with_point_returns_distances(api_client, catalog, es_down):
    body = api_client.get(SEARCH, {"lat": 25.3, "lng": 83.0}).json()
    assert body["meta"]["sort"] == "distance"
    assert body["data"][0]["slug"] == "kashi" and body["data"][0]["distance_km"] < 5


@pytest.mark.parametrize(
    "params",
    [{"lat": 10}, {"radius_km": 10}, {"sort": "distance"}, {"page": 1000, "page_size": 50}, {"sort": "random"}, {"q": "x" * 101}],
)
def test_search_validation(api_client, params):
    assert api_client.get(SEARCH, params).status_code == 400


def test_suggest(api_client, catalog, es_down):
    body = api_client.get(SUGGEST, {"q": "tiru"}).json()
    assert body["data"] == [{"slug": "tirupati", "name": {"en": "Sri Venkateswara Temple"}}]


def test_suggest_requires_query(api_client):
    assert api_client.get(SUGGEST).status_code == 400
