import django_filters

from .models import Temple
from .selectors.temples import apply_text_search


class TempleFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(
        method="filter_q", max_length=100, label="Text search across names, places, deity and region in every language."
    )
    deity = django_filters.CharFilter(field_name="deity__code", label="Deity code, e.g. Shiva.")
    region = django_filters.CharFilter(field_name="region__code", label="Region code, e.g. south.")
    architecture = django_filters.CharFilter(field_name="architecture__code", label="Architecture style code.")
    group = django_filters.CharFilter(field_name="groups__slug", distinct=True, label="Temple group slug, e.g. jyotirlinga.")

    class Meta:
        model = Temple
        fields = ["q", "deity", "region", "architecture", "group"]

    def filter_q(self, queryset, name, value):
        return apply_text_search(queryset, value)
