import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_deities_with_published_counts(api_client, catalog):
    data = api_client.get(reverse("v1:deity-list")).json()["data"]
    counts = {d["code"]: d["temple_count"] for d in data}
    assert counts["Shiva"] == 2 and counts["Vishnu"] == 1  # unpublished temple not counted
    assert data[0]["label"]["en"]


def test_deity_detail_by_code(api_client, catalog):
    assert api_client.get(reverse("v1:deity-detail", kwargs={"code": "Shiva"})).json()["data"]["label"]["hi"] == "शिव"


def test_regions(api_client, catalog):
    data = api_client.get(reverse("v1:region-list")).json()["data"]
    assert {r["code"]: r["temple_count"] for r in data} == {"south": 2, "north": 1}


def test_temple_groups_list_and_detail(api_client, catalog):
    groups = api_client.get(reverse("v1:temple-group-list")).json()["data"]
    assert groups[0]["members"] == ["kashi"] and groups[0]["total"] == 12
    group = api_client.get(reverse("v1:temple-group-detail", kwargs={"slug": "jyotirlinga"})).json()["data"]
    assert group["members"][0]["slug"] == "kashi"


def test_reference_lists_are_read_only(moderator_client, catalog):
    assert moderator_client.post(reverse("v1:deity-list"), {"code": "Zeus"}).status_code == 405
