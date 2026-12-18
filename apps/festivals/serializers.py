from rest_framework import serializers

from apps.common.fields import LocalizedTextField
from apps.temples.models import Temple

from .models import Festival


class FestivalSerializer(serializers.ModelSerializer):
    name = LocalizedTextField()
    place = LocalizedTextField()
    temple = serializers.SlugRelatedField(slug_field="slug", queryset=Temple.objects.all(), allow_null=True, required=False)
    slug = serializers.SlugField(max_length=80, required=False, help_text="Defaults to a slug of the English name.")
    is_past = serializers.BooleanField(read_only=True)

    class Meta:
        model = Festival
        fields = ["id", "slug", "date", "name", "place", "temple", "is_past"]
        read_only_fields = ["id", "is_past"]
        validators: list = []  # (date, slug) uniqueness is enforced by the service via full_clean
