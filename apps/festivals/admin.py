from django.contrib import admin

from .models import Festival


@admin.register(Festival)
class FestivalAdmin(admin.ModelAdmin):
    list_display = ["date", "slug", "temple"]
    list_filter = ["date"]
    list_select_related = ["temple"]
    search_fields = ["slug", "name__en"]
    autocomplete_fields = ["temple"]
    date_hierarchy = "date"
