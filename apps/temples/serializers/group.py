from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.common.fields import LocalizedTextField

from ..models import TempleGroup
from .temple import TempleListSerializer


class TempleGroupSerializer(serializers.ModelSerializer):
    name = LocalizedTextField()
    tint = serializers.SerializerMethodField()
    members = serializers.SerializerMethodField()

    class Meta:
        model = TempleGroup
        fields = ["id", "slug", "name", "total", "wiki_titles", "tint", "members"]
        read_only_fields = fields

    @extend_schema_field({"type": "array", "items": {"type": "string"}, "example": ["#F3D98B", "#B9792A"]})
    def get_tint(self, obj) -> list[str]:
        return [obj.tint_from, obj.tint_to]

    @extend_schema_field({"type": "array", "items": {"type": "string"}, "description": "Slugs of listed member temples."})
    def get_members(self, obj) -> list[str]:
        return [t.slug for t in obj.listed_members]


class TempleGroupDetailSerializer(TempleGroupSerializer):
    members = serializers.SerializerMethodField()

    @extend_schema_field(TempleListSerializer(many=True))
    def get_members(self, obj) -> list[dict]:
        return TempleListSerializer(obj.listed_members, many=True, context=self.context).data
