from rest_framework import serializers

from apps.common.fields import LocalizedTextField

from .queries import SortOrder

MAX_RESULT_WINDOW = 10_000  # Elasticsearch default index.max_result_window


class TempleSearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(max_length=100, required=False, allow_blank=True, default="", help_text="Free text, any language.")
    deity = serializers.CharField(max_length=32, required=False, help_text="Deity code, e.g. Shiva.")
    region = serializers.CharField(max_length=32, required=False, help_text="Region code, e.g. south.")
    architecture = serializers.CharField(max_length=32, required=False)
    group = serializers.SlugField(max_length=64, required=False, help_text="Temple group slug.")
    lat = serializers.FloatField(min_value=-90, max_value=90, required=False)
    lng = serializers.FloatField(min_value=-180, max_value=180, required=False)
    radius_km = serializers.FloatField(min_value=1, max_value=5000, required=False)
    sort = serializers.ChoiceField(
        choices=SortOrder.CHOICES,
        required=False,
        help_text="Defaults to relevance, or distance when a point is given without text.",
    )
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=50, default=20)

    def validate(self, attrs):
        if ("lat" in attrs) != ("lng" in attrs):
            raise serializers.ValidationError({"lat": "Provide both lat and lng."})
        if "lat" not in attrs and (attrs.get("radius_km") or attrs.get("sort") == SortOrder.DISTANCE):
            raise serializers.ValidationError({"lat": "lat and lng are required for radius or distance sorting."})
        if attrs["page"] * attrs["page_size"] > MAX_RESULT_WINDOW:
            raise serializers.ValidationError({"page": "Page is beyond the last available result."})
        attrs["query"] = attrs.pop("q").strip()
        return attrs


class SuggestQuerySerializer(serializers.Serializer):
    q = serializers.CharField(min_length=1, max_length=50)
    limit = serializers.IntegerField(min_value=1, max_value=20, default=8)


class SuggestionSerializer(serializers.Serializer):
    slug = serializers.CharField()
    name = LocalizedTextField()
