from rest_framework import serializers

from apps.common.fields import LocalizedTextField

from ..models import ArchitectureStyle, Deity, Region


class DeitySerializer(serializers.ModelSerializer):
    label = LocalizedTextField()
    temple_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Deity
        fields = ["code", "icon", "label", "temple_count"]


class RegionSerializer(serializers.ModelSerializer):
    label = LocalizedTextField()
    representative_temple = serializers.SlugRelatedField(slug_field="slug", read_only=True, allow_null=True)
    temple_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Region
        fields = ["code", "label", "representative_temple", "temple_count"]


class ArchitectureStyleSerializer(serializers.ModelSerializer):
    label = LocalizedTextField()
    temple_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ArchitectureStyle
        fields = ["code", "label", "temple_count"]
