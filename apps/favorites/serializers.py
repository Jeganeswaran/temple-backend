from rest_framework import serializers

from apps.temples.serializers.temple import TempleListSerializer

from .models import Favorite


class FavoriteSerializer(serializers.ModelSerializer):
    temple = TempleListSerializer(read_only=True)
    favorited_at = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = Favorite
        fields = ["temple", "favorited_at"]


class AddFavoriteSerializer(serializers.Serializer):
    temple = serializers.SlugField(max_length=64, help_text="Temple slug.")
