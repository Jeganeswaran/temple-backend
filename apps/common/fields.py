"""Serializer fields for localized JSON values, with accurate OpenAPI schemas."""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .constants import DEFAULT_LOCALE, LOCALES
from .validators import validate_localized_list, validate_localized_text

LOCALIZED_TEXT_SCHEMA = {
    "type": "object",
    "properties": {locale: {"type": "string"} for locale in LOCALES},
    "required": [DEFAULT_LOCALE],
    "additionalProperties": False,
    "example": {"en": "Shiva", "hi": "शिव", "te": "శివుడు", "ta": "சிவன்"},
}
LOCALIZED_LIST_SCHEMA = {
    "type": "object",
    "properties": {locale: {"type": "array", "items": {"type": "string"}} for locale in LOCALES},
    "required": [DEFAULT_LOCALE],
    "additionalProperties": False,
}


@extend_schema_field(LOCALIZED_TEXT_SCHEMA)
class LocalizedTextField(serializers.JSONField):
    def __init__(self, **kwargs):
        kwargs.setdefault("validators", []).append(validate_localized_text)
        super().__init__(**kwargs)


@extend_schema_field(LOCALIZED_LIST_SCHEMA)
class LocalizedListField(serializers.JSONField):
    def __init__(self, **kwargs):
        kwargs.setdefault("validators", []).append(validate_localized_list)
        super().__init__(**kwargs)
