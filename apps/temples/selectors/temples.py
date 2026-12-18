"""Read-side queries for temples. Views and other apps go through these, never raw querysets."""

import math
from collections.abc import Iterable

from django.db.models import FloatField, Prefetch, Q, QuerySet, Value
from django.db.models.functions import ASin, Cast, Cos, Least, Power, Radians, Sin, Sqrt

from apps.common.constants import LOCALES

from ..models import Temple, TempleGroup

EARTH_RADIUS_KM = 6371.0088
# Same fields the frontend searched across, in every locale.
TEXT_SEARCH_FIELDS = ("name", "tag", "location", "deity__label", "region__label")


def temple_queryset(*, include_unpublished: bool = False) -> QuerySet[Temple]:
    """Everything a temple card needs, in a constant number of queries."""
    qs = Temple.objects.select_related("deity", "region", "architecture").prefetch_related("opening_windows")
    return qs if include_unpublished else qs.filter(is_published=True)


def temple_detail_queryset(*, include_unpublished: bool = False) -> QuerySet[Temple]:
    return temple_queryset(include_unpublished=include_unpublished).prefetch_related(
        "schedule_entries",
        Prefetch("groups", queryset=TempleGroup.objects.only("id", "slug", "name", "sort_order")),
    )


def get_temple_by_slug(slug: str, *, include_unpublished: bool = False) -> Temple | None:
    return temple_detail_queryset(include_unpublished=include_unpublished).filter(slug=slug).first()


def apply_text_search(qs: QuerySet[Temple], query: str) -> QuerySet[Temple]:
    """Case-insensitive substring match across all locales (database fallback for search)."""
    query = (query or "").strip()
    if not query:
        return qs
    condition = Q(slug__icontains=query)
    for field in TEXT_SEARCH_FIELDS:
        for locale in LOCALES:
            condition |= Q(**{f"{field}__{locale}__icontains": query})
    return qs.filter(condition)


def suggest_temple_names(prefix: str, *, limit: int) -> list[Temple]:
    """Slug + name only, for autocomplete (database fallback)."""
    return list(apply_text_search(Temple.objects.filter(is_published=True), prefix).only("slug", "name")[:limit])


def filter_temples(
    qs: QuerySet[Temple],
    *,
    query: str | None = None,
    deity: str | None = None,
    region: str | None = None,
    architecture: str | None = None,
    group: str | None = None,
) -> QuerySet[Temple]:
    if deity:
        qs = qs.filter(deity__code=deity)
    if region:
        qs = qs.filter(region__code=region)
    if architecture:
        qs = qs.filter(architecture__code=architecture)
    if group:
        qs = qs.filter(groups__slug=group).distinct()
    if query:
        qs = apply_text_search(qs, query)
    return qs


def annotate_distance(qs: QuerySet[Temple], *, lat: float, lng: float) -> QuerySet[Temple]:
    """Adds `distance_km` (great-circle / haversine) from the given point."""
    lat_r = Radians(Cast("latitude", FloatField()))
    lng_r = Radians(Cast("longitude", FloatField()))
    origin_lat, origin_lng = math.radians(lat), math.radians(lng)
    half_dlat = (lat_r - Value(origin_lat)) / Value(2.0)
    half_dlng = (lng_r - Value(origin_lng)) / Value(2.0)
    a = Power(Sin(half_dlat), 2) + Cos(lat_r) * Value(math.cos(origin_lat)) * Power(Sin(half_dlng), 2)
    distance = Value(2 * EARTH_RADIUS_KM) * ASin(Least(Sqrt(a), Value(1.0)))
    return qs.annotate(distance_km=Cast(distance, FloatField()))


def get_nearest_temples(*, lat: float, lng: float, limit: int, exclude_id=None, max_km: float | None = None) -> list[Temple]:
    qs = annotate_distance(temple_queryset(), lat=lat, lng=lng)
    if exclude_id is not None:
        qs = qs.exclude(pk=exclude_id)
    if max_km is not None:
        qs = qs.filter(distance_km__lte=max_km)
    return list(qs.order_by("distance_km")[:limit])


def get_temples_in_order(ids: Iterable, *, qs: QuerySet[Temple] | None = None) -> list[Temple]:
    """Fetch temples by id, preserving the given order (e.g. search relevance)."""
    ids = [str(i) for i in ids]
    by_id = {str(t.pk): t for t in (qs if qs is not None else temple_queryset()).filter(pk__in=ids)}
    return [by_id[i] for i in ids if i in by_id]
