from django.db.models import Prefetch, QuerySet

from apps.temples.selectors.temples import temple_queryset

from .models import Favorite


def user_favorites(user) -> QuerySet[Favorite]:
    return Favorite.objects.filter(user=user, temple__is_published=True).prefetch_related(
        Prefetch("temple", queryset=temple_queryset())
    )
