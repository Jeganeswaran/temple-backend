"""
Index definition for temples and the mapping from a Temple row to a search document.
Localized fields are indexed per locale with a language-appropriate analyzer.
"""

from django.conf import settings

from apps.common.constants import LOCALES

ANALYSIS = {
    "filter": {
        "english_stop": {"type": "stop", "stopwords": "_english_"},
        "english_stemmer": {"type": "stemmer", "language": "english"},
        "english_possessive": {"type": "stemmer", "language": "possessive_english"},
        "hindi_stop": {"type": "stop", "stopwords": "_hindi_"},
        "hindi_stemmer": {"type": "stemmer", "language": "hindi"},
    },
    "analyzer": {
        # asciifolding lets "Kashi" match "Kāshī"
        "en_text": {
            "tokenizer": "standard",
            "filter": ["english_possessive", "lowercase", "asciifolding", "english_stop", "english_stemmer"],
        },
        "hi_text": {
            "tokenizer": "standard",
            "filter": ["lowercase", "decimal_digit", "indic_normalization", "hindi_normalization", "hindi_stop", "hindi_stemmer"],
        },
        # Elasticsearch ships no Telugu/Tamil stemmers; normalise script variants instead.
        "indic_text": {"tokenizer": "standard", "filter": ["lowercase", "decimal_digit", "indic_normalization"]},
        "suggest_text": {"tokenizer": "standard", "filter": ["lowercase", "asciifolding", "indic_normalization"]},
    },
    "normalizer": {"sort_normalizer": {"type": "custom", "filter": ["lowercase", "asciifolding"]}},
}

LOCALE_ANALYZERS = {"en": "en_text", "hi": "hi_text", "te": "indic_text", "ta": "indic_text"}


def _localized(*, sortable: bool = False) -> dict:
    properties = {}
    for locale in LOCALES:
        field = {"type": "text", "analyzer": LOCALE_ANALYZERS[locale]}
        if sortable and locale == "en":
            field["fields"] = {"sort": {"type": "keyword", "normalizer": "sort_normalizer"}}
        properties[locale] = field
    return {"properties": properties}


MAPPINGS = {
    "dynamic": "strict",
    "properties": {
        "slug": {"type": "keyword"},
        "is_published": {"type": "boolean"},
        "sort_order": {"type": "integer"},
        "name": _localized(sortable=True),
        "tag": _localized(),
        "location": _localized(),
        "description": _localized(),
        "history": _localized(),
        "festivals": _localized(),
        "deity": {"type": "keyword"},
        "deity_label": _localized(),
        "region": {"type": "keyword"},
        "region_label": _localized(),
        "architecture": {"type": "keyword"},
        "architecture_label": _localized(),
        "groups": {"type": "keyword"},
        "group_names": _localized(),
        "point": {"type": "geo_point"},
        "suggest": {"type": "search_as_you_type", "analyzer": "suggest_text"},
        "updated_at": {"type": "date"},
    },
}


def index_settings() -> dict:
    return {
        "number_of_shards": 1,
        "number_of_replicas": settings.ELASTICSEARCH.get("REPLICAS", 0),
        "analysis": ANALYSIS,
    }


def _texts(value: dict | None) -> dict:
    value = value or {}
    return {locale: value[locale] for locale in LOCALES if value.get(locale)}


def _lists(value: dict | None) -> dict:
    value = value or {}
    return {locale: list(value[locale]) for locale in LOCALES if value.get(locale)}


def temple_document(temple) -> dict:
    """Requires deity/region/architecture selected and `groups` prefetched."""
    groups = list(temple.groups.all())
    group_names = {locale: [g.name[locale] for g in groups if g.name.get(locale)] for locale in LOCALES}
    suggestions = {temple.slug}
    for value in (temple.name, temple.tag or {}):
        suggestions.update(text for text in value.values() if text)
    return {
        "slug": temple.slug,
        "is_published": temple.is_published,
        "sort_order": temple.sort_order,
        "name": _texts(temple.name),
        "tag": _texts(temple.tag),
        "location": _texts(temple.location),
        "description": _texts(temple.description),
        "history": _texts(temple.history),
        "festivals": _lists(temple.festival_names),
        "deity": temple.deity.code,
        "deity_label": _texts(temple.deity.label),
        "region": temple.region.code,
        "region_label": _texts(temple.region.label),
        "architecture": temple.architecture.code,
        "architecture_label": _texts(temple.architecture.label),
        "groups": [g.slug for g in groups],
        "group_names": {k: v for k, v in group_names.items() if v},
        "point": {"lat": float(temple.latitude), "lon": float(temple.longitude)},
        "suggest": sorted(suggestions),
        "updated_at": temple.updated_at.isoformat(),
    }
