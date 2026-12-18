from rest_framework import serializers


class ErrorResponseSerializer(serializers.Serializer):
    """Documents the error envelope produced by `api_exception_handler`."""

    success = serializers.BooleanField(default=False)
    message = serializers.CharField()
    code = serializers.CharField()
    errors = serializers.DictField()


class MessageSerializer(serializers.Serializer):
    detail = serializers.CharField()
