from django.contrib import admin

from .models import ArchitectureStyle, Deity, OpeningWindow, Region, ScheduleEntry, Temple, TempleGroup


class ReferenceAdmin(admin.ModelAdmin):
    list_display = ["code", "__str__", "sort_order"]
    ordering = ["sort_order", "code"]
    search_fields = ["code"]


admin.site.register(Deity, ReferenceAdmin)
admin.site.register(ArchitectureStyle, ReferenceAdmin)


@admin.register(Region)
class RegionAdmin(ReferenceAdmin):
    list_select_related = ["representative_temple"]
    autocomplete_fields = ["representative_temple"]


class OpeningWindowInline(admin.TabularInline):
    model = OpeningWindow
    extra = 0


class ScheduleEntryInline(admin.TabularInline):
    model = ScheduleEntry
    extra = 0


@admin.register(Temple)
class TempleAdmin(admin.ModelAdmin):
    list_display = ["slug", "__str__", "deity", "region", "architecture", "is_published", "updated_at"]
    list_filter = ["is_published", "deity", "region", "architecture"]
    list_select_related = ["deity", "region", "architecture"]
    search_fields = ["slug", "name__en", "location__en"]
    readonly_fields = ["id", "created_at", "updated_at"]
    inlines = [OpeningWindowInline, ScheduleEntryInline]


@admin.register(TempleGroup)
class TempleGroupAdmin(admin.ModelAdmin):
    list_display = ["slug", "__str__", "total", "sort_order"]
    search_fields = ["slug", "name__en"]
    filter_horizontal = ["members"]
