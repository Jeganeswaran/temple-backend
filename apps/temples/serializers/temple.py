"""
Temple representations. The response shape mirrors the frontend's `Temple` type
(coordinates/era/tint/open_hours as nested values) in snake_case.
"""

import itertools

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.common.fields import LocalizedListField, LocalizedTextField
from apps.common.validators import hex_color_validator, validate_clock_time

from ..models import ArchitectureStyle, Deity, DressCode, EraKind, Region, ScheduleEvent, Temple


class CoordinatesSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)


class EraSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=EraKind.choices)
    year = serializers.IntegerField(required=False, allow_null=True, min_value=-5000, max_value=2100)
    circa = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs["kind"] == EraKind.DATED and attrs.get("year") is None:
            raise serializers.ValidationError({"year": "A year is required for a dated era."})
        if attrs["kind"] == EraKind.ANCIENT:
            attrs.update(year=None, circa=False)
        return attrs


class ScheduleEntrySerializer(serializers.Serializer):
    event = serializers.ChoiceField(choices=ScheduleEvent.choices)
    time = serializers.CharField(max_length=40)


ClockField = lambda: serializers.CharField(max_length=5, validators=[validate_clock_time])  # noqa: E731


class OpeningWindowField(serializers.ListField):
    """["HH:MM", "HH:MM"] — open, close."""

    def __init__(self, **kwargs):
        super().__init__(child=ClockField(), min_length=2, max_length=2, **kwargs)

    def to_internal_value(self, data):
        opens, closes = super().to_internal_value(data)
        if opens >= closes:
            raise serializers.ValidationError("Opening time must be before closing time.")
        return [opens, closes]


def _coordinates(temple: Temple) -> dict:
    return {"lat": float(temple.latitude), "lng": float(temple.longitude)}


class TempleListSerializer(serializers.ModelSerializer):
    """Card-sized representation used by lists, search results and favourites."""

    name = LocalizedTextField()
    tag = LocalizedTextField(allow_null=True)
    location = LocalizedTextField()
    description = LocalizedTextField()
    deity = serializers.SlugRelatedField(slug_field="code", read_only=True)
    region = serializers.SlugRelatedField(slug_field="code", read_only=True)
    coordinates = serializers.SerializerMethodField()
    tint = serializers.SerializerMethodField()
    open_hours = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Temple
        fields = [
            "id",
            "slug",
            "name",
            "tag",
            "location",
            "description",
            "deity",
            "region",
            "coordinates",
            "wiki_titles",
            "cover_image",
            "tint",
            "silhouette",
            "open_hours",
            "distance_km",
        ]
        read_only_fields = fields

    @extend_schema_field(CoordinatesSerializer)
    def get_coordinates(self, obj) -> dict:
        return _coordinates(obj)

    @extend_schema_field(
        {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 2, "example": ["#F9C46B", "#D9631E"]}
    )
    def get_tint(self, obj) -> list[str]:
        return [obj.tint_from, obj.tint_to]

    @extend_schema_field(
        {"type": "array", "items": {"type": "array", "items": {"type": "string"}}, "example": [["05:00", "12:30"]]}
    )
    def get_open_hours(self, obj) -> list[list[str]]:
        return [[w.opens_at, w.closes_at] for w in obj.opening_windows.all()]

    @extend_schema_field(OpenApiTypes.FLOAT)
    def get_distance_km(self, obj) -> float | None:
        distance = getattr(obj, "distance_km", None)
        return round(distance, 1) if distance is not None else None


class TempleDetailSerializer(TempleListSerializer):
    history = LocalizedTextField()
    festivals = LocalizedListField(source="festival_names")
    architecture = serializers.SlugRelatedField(slug_field="code", read_only=True)
    era = serializers.SerializerMethodField()
    best_months = serializers.SerializerMethodField()
    schedule = serializers.SerializerMethodField()
    groups = serializers.SlugRelatedField(slug_field="slug", many=True, read_only=True)

    class Meta(TempleListSerializer.Meta):
        fields = [
            *TempleListSerializer.Meta.fields,
            "history",
            "festivals",
            "architecture",
            "era",
            "best_months",
            "airport",
            "railway",
            "dress_code",
            "website",
            "schedule",
            "groups",
            "is_published",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    @extend_schema_field(EraSerializer)
    def get_era(self, obj) -> dict:
        if obj.era_kind == EraKind.ANCIENT:
            return {"kind": EraKind.ANCIENT}
        return {"kind": EraKind.DATED, "year": obj.era_year, "circa": obj.era_circa}

    @extend_schema_field({"type": "array", "items": {"type": "integer"}, "example": [9, 2]})
    def get_best_months(self, obj) -> list[int]:
        return [obj.best_month_from, obj.best_month_to]

    @extend_schema_field(ScheduleEntrySerializer(many=True))
    def get_schedule(self, obj) -> list[dict]:
        return [{"event": e.event, "time": e.time} for e in obj.schedule_entries.all()]


class TempleWriteSerializer(serializers.Serializer):
    """Create / update payload (moderators). Nested lists replace the stored lists wholesale."""

    slug = serializers.SlugField(max_length=64)
    name = LocalizedTextField()
    tag = LocalizedTextField(required=False, allow_null=True)
    location = LocalizedTextField()
    description = LocalizedTextField()
    history = LocalizedTextField()
    festivals = LocalizedListField(required=False)
    deity = serializers.SlugRelatedField(slug_field="code", queryset=Deity.objects.all())
    region = serializers.SlugRelatedField(slug_field="code", queryset=Region.objects.all())
    architecture = serializers.SlugRelatedField(slug_field="code", queryset=ArchitectureStyle.objects.all())
    coordinates = CoordinatesSerializer()
    era = EraSerializer()
    best_months = serializers.ListField(child=serializers.IntegerField(min_value=1, max_value=12), min_length=2, max_length=2)
    airport = serializers.CharField(max_length=200, required=False, allow_blank=True)
    railway = serializers.CharField(max_length=200, required=False, allow_blank=True)
    dress_code = serializers.ChoiceField(choices=DressCode.choices, required=False)
    website = serializers.URLField(required=False, allow_blank=True)
    wiki_titles = serializers.ListField(child=serializers.CharField(max_length=200), required=False, max_length=10)
    cover_image = serializers.URLField(required=False, allow_blank=True)
    tint = serializers.ListField(child=serializers.CharField(validators=[hex_color_validator]), min_length=2, max_length=2)
    silhouette = serializers.IntegerField(min_value=0, max_value=2, required=False)
    open_hours = serializers.ListField(child=OpeningWindowField(), required=False, max_length=6)
    schedule = ScheduleEntrySerializer(many=True, required=False)
    is_published = serializers.BooleanField(required=False)

    def validate_open_hours(self, windows):
        ordered = sorted(windows)
        for (_, previous_close), (next_open, _) in itertools.pairwise(ordered):
            if next_open < previous_close:
                raise serializers.ValidationError("Opening windows must not overlap.")
        return windows

    def validate_slug(self, slug):
        others = Temple.objects.filter(slug=slug)
        if self.instance is not None:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError("A temple with this slug already exists.")
        return slug
