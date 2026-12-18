from django.contrib import admin

from .models import Favorite


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ["user", "temple", "created_at"]
    list_select_related = ["user", "temple"]
    raw_id_fields = ["user", "temple"]
