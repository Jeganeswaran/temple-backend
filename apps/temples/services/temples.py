"""Write operations on temples. Each runs in one transaction so a temple and its lists stay consistent."""

from decimal import Decimal

from django.db import transaction

from ..models import OpeningWindow, ScheduleEntry, Temple

_CHILD_KEYS = ("open_hours", "schedule")


def _decimal6(value: float) -> Decimal:
    return Decimal(f"{value:.6f}")


def _to_model_fields(data: dict) -> dict:
    """Map the API's nested value objects onto model columns."""
    fields = {k: v for k, v in data.items() if k not in _CHILD_KEYS}
    if "coordinates" in fields:
        coords = fields.pop("coordinates")
        fields.update(latitude=_decimal6(coords["lat"]), longitude=_decimal6(coords["lng"]))
    if "era" in fields:
        era = fields.pop("era")
        fields.update(era_kind=era["kind"], era_year=era.get("year"), era_circa=era.get("circa", False))
    if "best_months" in fields:
        fields["best_month_from"], fields["best_month_to"] = fields.pop("best_months")
    if "tint" in fields:
        fields["tint_from"], fields["tint_to"] = fields.pop("tint")
    if "festivals" in fields:
        fields["festival_names"] = fields.pop("festivals")
    return fields


def _replace_opening_windows(temple: Temple, windows: list[list[str]]) -> None:
    temple.opening_windows.all().delete()
    OpeningWindow.objects.bulk_create(
        OpeningWindow(temple=temple, opens_at=opens, closes_at=closes, position=i) for i, (opens, closes) in enumerate(windows)
    )


def _replace_schedule(temple: Temple, entries: list[dict]) -> None:
    temple.schedule_entries.all().delete()
    ScheduleEntry.objects.bulk_create(
        ScheduleEntry(temple=temple, event=e["event"], time=e["time"], position=i) for i, e in enumerate(entries)
    )


@transaction.atomic
def create_temple(data: dict) -> Temple:
    temple = Temple(**_to_model_fields(data))
    temple.full_clean()
    temple.save()
    _replace_opening_windows(temple, data.get("open_hours", []))
    _replace_schedule(temple, data.get("schedule", []))
    return temple


@transaction.atomic
def update_temple(temple: Temple, data: dict) -> Temple:
    for field, value in _to_model_fields(data).items():
        setattr(temple, field, value)
    temple.full_clean()
    temple.save()
    if "open_hours" in data:
        _replace_opening_windows(temple, data["open_hours"])
    if "schedule" in data:
        _replace_schedule(temple, data["schedule"])
    return temple


def delete_temple(temple: Temple) -> None:
    temple.delete()
