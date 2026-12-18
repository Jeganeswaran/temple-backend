from django.db import IntegrityError, transaction
from rest_framework.exceptions import NotFound

from apps.temples.selectors.temples import temple_queryset

from .models import Favorite


def _published_temple(slug: str):
    temple = temple_queryset().filter(slug=slug).first()
    if temple is None:
        raise NotFound("Temple not found.")
    return temple


def add_favorite(*, user, temple_slug: str) -> tuple[Favorite, bool]:
    """Idempotent: favouriting twice returns the existing favourite."""
    temple = _published_temple(temple_slug)
    try:
        with transaction.atomic():
            return Favorite.objects.get_or_create(user=user, temple=temple)
    except IntegrityError:  # concurrent duplicate request
        return Favorite.objects.get(user=user, temple=temple), False


def remove_favorite(*, user, temple_slug: str) -> None:
    """Idempotent: removing a temple that is not a favourite is not an error."""
    Favorite.objects.filter(user=user, temple__slug=temple_slug).delete()
