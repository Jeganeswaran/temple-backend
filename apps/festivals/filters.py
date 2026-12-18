import django_filters

from .models import Festival
from .selectors import today_ist


class FestivalFilter(django_filters.FilterSet):
    when = django_filters.ChoiceFilter(
        choices=[("upcoming", "Upcoming"), ("past", "Past")], method="filter_when", label="upcoming | past"
    )
    temple = django_filters.CharFilter(field_name="temple__slug")
    date_from = django_filters.DateFilter(field_name="date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="date", lookup_expr="lte")
    year = django_filters.NumberFilter(field_name="date", lookup_expr="year")

    class Meta:
        model = Festival
        fields = ["when", "temple", "date_from", "date_to", "year"]

    def filter_when(self, queryset, name, value):
        today = today_ist()
        return queryset.filter(date__gte=today) if value == "upcoming" else queryset.filter(date__lt=today)
