"""Reusable validators for value objects stored on models."""

import re

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

from .constants import DEFAULT_LOCALE, LOCALES

hex_color_validator = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Enter a colour as #RRGGBB.")

_CLOCK_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$|^24:00$")


def validate_clock_time(value: str) -> None:
    """'HH:MM' on a 24-hour clock; '24:00' marks midnight at the end of the day."""
    if not isinstance(value, str) or not _CLOCK_RE.match(value):
        raise ValidationError("Enter a time as HH:MM (00:00–24:00).", code="invalid_time")


def _check_locale_keys(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValidationError("Expected an object keyed by locale.", code="invalid_localized")
    unknown = set(value) - set(LOCALES)
    if unknown:
        raise ValidationError(
            f"Unsupported locale(s): {', '.join(sorted(unknown))}. Use {', '.join(LOCALES)}.",
            code="invalid_locale",
        )
    if DEFAULT_LOCALE not in value:
        raise ValidationError(f"The '{DEFAULT_LOCALE}' translation is required.", code="missing_default_locale")
    return value


def validate_localized_text(value: object) -> None:
    """{'en': '...', 'hi': '...'} — English required, other supported locales optional."""
    for locale, text in _check_locale_keys(value).items():
        if not isinstance(text, str):
            raise ValidationError(f"'{locale}' must be a string.", code="invalid_localized")
    if not value[DEFAULT_LOCALE].strip():
        raise ValidationError(f"The '{DEFAULT_LOCALE}' translation cannot be blank.", code="blank_default_locale")


def validate_localized_list(value: object) -> None:
    """{'en': ['...'], 'hi': ['...']} — a translated list of short strings."""
    for locale, items in _check_locale_keys(value).items():
        if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
            raise ValidationError(f"'{locale}' must be a list of strings.", code="invalid_localized")


def validate_string_list(value: object) -> None:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ValidationError("Expected a list of non-empty strings.", code="invalid_list")
