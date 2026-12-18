from django.db.models import Count, Prefetch, Q, QuerySet

from ..models import ArchitectureStyle, Deity, Region, Temple, TempleGroup

_published = Q(temples__is_published=True)


def deities_with_counts() -> QuerySet[Deity]:
    return Deity.objects.annotate(temple_count=Count("temples", filter=_published))


def regions_with_counts() -> QuerySet[Region]:
    return Region.objects.select_related("representative_temple").annotate(temple_count=Count("temples", filter=_published))


def architecture_styles_with_counts() -> QuerySet[ArchitectureStyle]:
    return ArchitectureStyle.objects.annotate(temple_count=Count("temples", filter=_published))


def temple_groups() -> QuerySet[TempleGroup]:
    published_members = Temple.objects.filter(is_published=True).only("id", "slug")
    return TempleGroup.objects.prefetch_related(Prefetch("members", queryset=published_members, to_attr="listed_members"))


def temple_group_detail() -> QuerySet[TempleGroup]:
    from .temples import temple_queryset

    return TempleGroup.objects.prefetch_related(Prefetch("members", queryset=temple_queryset(), to_attr="listed_members"))
