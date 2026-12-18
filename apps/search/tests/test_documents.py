import pytest

from apps.search.documents import MAPPINGS, temple_document
from apps.search.indexing import _indexable_temples

pytestmark = pytest.mark.django_db


def test_document_contents(catalog):
    doc = temple_document(_indexable_temples().get(slug="kashi"))
    assert doc["deity"] == "Shiva" and doc["deity_label"]["hi"] == "शिव"
    assert doc["groups"] == ["jyotirlinga"] and doc["group_names"] == {"en": ["12 Jyotirlingas"]}
    assert doc["point"] == {"lat": 25.3109, "lon": 83.0107}
    assert {"kashi", "Kashi Vishwanath Temple", "काशी विश्वनाथ मंदिर"} <= set(doc["suggest"])
    assert doc["tag"] == {}  # empty locales are omitted


def test_document_matches_strict_mapping(catalog):
    """The index mapping is `dynamic: strict`, so every document field must be mapped."""
    doc = temple_document(_indexable_temples().get(slug="tirupati"))
    assert set(doc) == set(MAPPINGS["properties"])
