from datetime import date

from django.db.models import BooleanField, Case, QuerySet, Value, When
from django.utils import timezone

from .models import Festival


def today_ist() -> date:
    return timezone.localdate()  # TIME_ZONE is Asia/Kolkata


def festival_calendar(today: date | None = None) -> QuerySet[Festival]:
    """Upcoming festivals first (soonest first), concluded ones after — as the frontend lists them."""
    today = today or today_ist()
    return (
        Festival.objects.select_related("temple")
        .annotate(is_past=Case(When(date__lt=today, then=Value(True)), default=Value(False), output_field=BooleanField()))
        .order_by("is_past", "date", "slug")
    )


def get_next_festival(today: date | None = None) -> Festival | None:
    today = today or today_ist()
    return festival_calendar(today).filter(date__gte=today).first()
