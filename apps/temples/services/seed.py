"""
Idempotent import of the catalogue exported from the frontend's static data
(`fixtures/catalog_seed.json`, camelCase keys as in the TypeScript source).
"""

from django.db import transaction

from ..models import ArchitectureStyle, Deity, Region, Temple, TempleGroup
from .temples import create_temple, update_temple


def _temple_payload(raw: dict, references: dict, index: int) -> dict:
    return {
        "slug": raw["id"],
        "name": raw["name"],
        "tag": raw.get("tag"),
        "location": raw["location"],
        "description": raw["description"],
        "history": raw["history"],
        "festivals": raw.get("festivals", {}),
        "deity": references["deity"][raw["deity"]],
        "region": references["region"][raw["region"]],
        "architecture": references["architecture"][raw["architecture"]],
        "coordinates": raw["coordinates"],
        "era": raw["era"],
        "best_months": raw["bestMonths"],
        "airport": raw.get("airport", ""),
        "railway": raw.get("railway", ""),
        "dress_code": raw.get("dressCode", "modest"),
        "website": raw.get("website", ""),
        "wiki_titles": raw.get("wikiTitles", []),
        "cover_image": raw.get("coverImage", ""),
        "tint": raw["tint"],
        "silhouette": raw.get("silhouette", 0),
        "open_hours": raw.get("openHours", []),
        "schedule": raw.get("schedule", []),
        "sort_order": index,
    }


@transaction.atomic
def import_catalog(data: dict) -> dict[str, int]:
    references = {"deity": {}, "region": {}, "architecture": {}}
    for i, (code, raw) in enumerate(data["deities"].items()):
        references["deity"][code], _ = Deity.objects.update_or_create(
            code=code, defaults={"label": raw["label"], "icon": raw.get("icon", ""), "sort_order": i}
        )
    for i, (code, raw) in enumerate(data["regions"].items()):
        references["region"][code], _ = Region.objects.update_or_create(
            code=code, defaults={"label": raw["label"], "sort_order": i}
        )
    for i, (code, label) in enumerate(data["architecture_styles"].items()):
        references["architecture"][code], _ = ArchitectureStyle.objects.update_or_create(
            code=code, defaults={"label": label, "sort_order": i}
        )

    temples = {}
    for i, raw in enumerate(data["temples"]):
        payload = _temple_payload(raw, references, i)
        existing = Temple.objects.filter(slug=payload["slug"]).first()
        temples[payload["slug"]] = update_temple(existing, payload) if existing else create_temple(payload)

    for code, raw in data["regions"].items():
        region = references["region"][code]
        region.representative_temple = temples.get(raw.get("representativeTempleId"))
        region.save(update_fields=["representative_temple", "updated_at"])

    for i, raw in enumerate(data["temple_groups"]):
        group, _ = TempleGroup.objects.update_or_create(
            slug=raw["id"],
            defaults={
                "name": raw["name"],
                "total": raw["total"],
                "wiki_titles": raw.get("wikiTitles", []),
                "tint_from": raw["tint"][0],
                "tint_to": raw["tint"][1],
                "sort_order": i,
            },
        )
        group.members.set([temples[slug] for slug in raw.get("members", []) if slug in temples])

    return {
        "deities": len(references["deity"]),
        "regions": len(references["region"]),
        "architecture_styles": len(references["architecture"]),
        "temples": len(temples),
        "temple_groups": len(data["temple_groups"]),
    }
