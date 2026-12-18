"""
Read side of search. Elasticsearch provides relevance, typo tolerance and multilingual
analysis; if it is unreachable we degrade to the database's substring search so the
site keeps working. The response reports which backend answered.
"""

import logging
from dataclasses import dataclass

from apps.temples.selectors.temples import (
    annotate_distance,
    filter_temples,
    get_temples_in_order,
    suggest_temple_names,
    temple_queryset,
)

from .client import SEARCH_ERRORS, get_client, temples_alias
from .queries import SortOrder, TempleSearchParams, build_search_request, build_suggest_request

logger = logging.getLogger(__name__)

ELASTICSEARCH = "elasticsearch"
DATABASE = "database"


@dataclass(frozen=True)
class SearchPage:
    temples: list
    total: int
    backend: str


def _base_queryset(p: TempleSearchParams):
    qs = temple_queryset()
    return annotate_distance(qs, lat=p.lat, lng=p.lng) if p.has_point else qs


def _search_elasticsearch(p: TempleSearchParams) -> SearchPage:
    response = get_client().search(index=temples_alias(), **build_search_request(p))
    ids = [hit["_id"] for hit in response["hits"]["hits"]]
    return SearchPage(get_temples_in_order(ids, qs=_base_queryset(p)), response["hits"]["total"]["value"], ELASTICSEARCH)


def _search_database(p: TempleSearchParams) -> SearchPage:
    qs = filter_temples(
        _base_queryset(p), query=p.query, deity=p.deity, region=p.region, architecture=p.architecture, group=p.group
    )
    if p.has_point and p.radius_km:
        qs = qs.filter(distance_km__lte=p.radius_km)
    sort = p.effective_sort
    if sort == SortOrder.DISTANCE and p.has_point:
        qs = qs.order_by("distance_km")
    elif sort == SortOrder.NAME:
        qs = qs.order_by("name__en")
    total = qs.count()
    return SearchPage(list(qs[p.offset : p.offset + p.page_size]), total, DATABASE)


def search_temples(p: TempleSearchParams) -> SearchPage:
    try:
        return _search_elasticsearch(p)
    except SEARCH_ERRORS as exc:
        logger.warning("Elasticsearch unavailable, using database search: %s", exc)
        return _search_database(p)


def suggest_temples(prefix: str, limit: int = 8) -> tuple[list[dict], str]:
    try:
        response = get_client().search(index=temples_alias(), **build_suggest_request(prefix, limit))
        return [{"slug": h["_source"]["slug"], "name": h["_source"]["name"]} for h in response["hits"]["hits"]], ELASTICSEARCH
    except SEARCH_ERRORS as exc:
        logger.warning("Elasticsearch unavailable, using database suggestions: %s", exc)
        temples = suggest_temple_names(prefix, limit=limit)
        return [{"slug": t.slug, "name": t.name} for t in temples], DATABASE
