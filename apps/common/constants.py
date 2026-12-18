"""Project-wide constants shared by several apps."""

from django.db import models

# Locales supported by the frontend. English is the required fallback.
LOCALES: tuple[str, ...] = ("en", "hi", "te", "ta")
DEFAULT_LOCALE = "en"


class Locale(models.TextChoices):
    ENGLISH = "en", "English"
    HINDI = "hi", "हिन्दी"
    TELUGU = "te", "తెలుగు"
    TAMIL = "ta", "தமிழ்"
