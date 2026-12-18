from rest_framework import serializers

from ..models import User


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "preferred_language", "role", "date_joined"]
        read_only_fields = ["id", "email", "role", "date_joined"]
