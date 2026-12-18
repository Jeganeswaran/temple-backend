"""Pure functions building Elasticsearch request bodies (keyword arguments for `Elasticsearch.search`)."""

from dataclasses import dataclass

from apps.common.constants import LOCALES


class SortOrder:
    RELEVANCE = "relevance"
    DISTANCE = "distance"
    NAME = "name"
    CHOICES = (RELEVANCE, DISTANCE, NAME)


@dataclass(frozen=True)
class TempleSearchParams:
    query: str = ""
    deity: str | None = None
    region: str | None = None
    architecture: str | None = None
    group: str | None = None
    lat: float | None = None
    lng: float | None = None
    radius_km: float | None = None
    sort: str | None = None
    page: int = 1
    page_size: int = 20

    @property
    def has_point(self) -> bool:
        return self.lat is not None and self.lng is not None

    @property
    def effective_sort(self) -> str:
        if self.sort:
            return self.sort
        if not self.query and self.has_point:
            return SortOrder.DISTANCE
        return SortOrder.RELEVANCE

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def _weighted(field: str, boost: float) -> list[str]:
    return [f"{field}.{locale}^{boost:g}" for locale in LOCALES]


TEXT_FIELDS = [
    *_weighted("name", 4),
    *_weighted("tag", 3),
    *_weighted("location", 2),
    *_weighted("deity_label", 2),
    *_weighted("region_label", 1.5),
    *_weighted("group_names", 1.5),
    *_weighted("festivals", 1),
    *_weighted("architecture_label", 1),
    *_weighted("description", 1),
    *_weighted("history", 0.5),
]
SUGGEST_FIELDS = ["suggest", "suggest._2gram", "suggest._3gram"]


def _filters(p: TempleSearchParams) -> list[dict]:
    filters: list[dict] = [{"term": {"is_published": True}}]
    for field, value in (("deity", p.deity), ("region", p.region), ("architecture", p.architecture), ("groups", p.group)):
        if value:
            filters.append({"term": {field: value}})
    if p.has_point and p.radius_km:
        filters.append({"geo_distance": {"distance": f"{p.radius_km}km", "point": {"lat": p.lat, "lon": p.lng}}})
    return filters


def _text_query(query: str) -> dict:
    return {
        "bool": {
            "should": [
                # Whole words, typo tolerant, across every language.
                {
                    "multi_match": {
                        "query": query,
                        "fields": TEXT_FIELDS,
                        "type": "best_fields",
                        "fuzziness": "AUTO",
                        "prefix_length": 1,
                    }
                },
                # Partially typed words ("tiru" -> Tirupati).
                {"multi_match": {"query": query, "fields": SUGGEST_FIELDS, "type": "bool_prefix", "boost": 2}},
            ],
            "minimum_should_match": 1,
        }
    }


def _sort(p: TempleSearchParams) -> list:
    sort = p.effective_sort
    if sort == SortOrder.DISTANCE and p.has_point:
        return [{"_geo_distance": {"point": {"lat": p.lat, "lon": p.lng}, "order": "asc", "unit": "km"}}]
    if sort == SortOrder.NAME:
        return [{"name.en.sort": "asc"}]
    return ["_score", {"sort_order": "asc"}] if p.query else [{"sort_order": "asc"}]


def build_search_request(p: TempleSearchParams) -> dict:
    return {
        "query": {"bool": {"must": [_text_query(p.query) if p.query else {"match_all": {}}], "filter": _filters(p)}},
        "sort": _sort(p),
        "from_": p.offset,
        "size": p.page_size,
        "source": False,  # ids only — rows are loaded from the database, the source of truth
        "track_total_hits": True,
    }


def build_suggest_request(prefix: str, limit: int) -> dict:
    return {
        "query": {
            "bool": {
                "must": [{"multi_match": {"query": prefix, "fields": SUGGEST_FIELDS, "type": "bool_prefix"}}],
                "filter": [{"term": {"is_published": True}}],
            }
        },
        "size": limit,
        "source": ["slug", "name"],
    }
