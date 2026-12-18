from django.db import transaction
from django.utils.text import slugify

from apps.temples.models import Temple

from .models import Festival


def _slug_for(name: dict) -> str:
    return slugify(name["en"])[:80]


@transaction.atomic
def create_festival(data: dict) -> Festival:
    festival = Festival(slug=data.get("slug") or _slug_for(data["name"]), **{k: v for k, v in data.items() if k != "slug"})
    festival.full_clean()
    festival.save()
    return festival


@transaction.atomic
def update_festival(festival: Festival, data: dict) -> Festival:
    for field, value in data.items():
        setattr(festival, field, value)
    festival.full_clean()
    festival.save()
    return festival


@transaction.atomic
def import_festivals(items: list[dict]) -> int:
    """Idempotent import keyed by (date, slug). `templeId` is the temple slug."""
    temples = {t.slug: t for t in Temple.objects.filter(slug__in=[i.get("templeId") for i in items])}
    for item in items:
        Festival.objects.update_or_create(
            date=item["date"],
            slug=_slug_for(item["name"]),
            defaults={"name": item["name"], "place": item["place"], "temple": temples.get(item.get("templeId"))},
        )
    return len(items)
