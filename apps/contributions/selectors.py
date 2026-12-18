from django.db.models import QuerySet

from apps.common.permissions import is_moderator

from .models import ContactMessage, TempleSubmission


def submissions_visible_to(user) -> QuerySet[TempleSubmission]:
    qs = TempleSubmission.objects.select_related("deity", "region", "reviewed_by").prefetch_related("photos")
    return qs if is_moderator(user) else qs.filter(submitted_by=user)


def contact_messages() -> QuerySet[ContactMessage]:
    return ContactMessage.objects.select_related("resolved_by")
