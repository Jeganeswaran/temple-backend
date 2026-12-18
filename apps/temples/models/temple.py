from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.common.models import BaseModel
from apps.common.validators import (
    hex_color_validator,
    validate_clock_time,
    validate_localized_list,
    validate_localized_text,
    validate_string_list,
)

from .reference import ArchitectureStyle, Deity, Region


class EraKind(models.TextChoices):
    ANCIENT = "ancient", "Ancient (undated)"
    DATED = "dated", "Dated"


class DressCode(models.TextChoices):
    STRICT = "strict", "Strict traditional attire"
    MODEST = "modest", "Modest attire"


class ScheduleEvent(models.TextChoices):
    OPEN = "open", "Temple opens"
    SUPRABHATAM = "suprabhatam", "Suprabhatam"
    MANGALA = "mangala", "Mangala Aarti"
    DARSHAN = "darshan", "Darshan"
    MORNING_DARSHAN = "morningDarshan", "Morning Darshan"
    EVENING_DARSHAN = "eveningDarshan", "Evening Darshan"
    BREAK = "break", "Afternoon closure"
    AARTI = "aarti", "Aarti"
    EVENING_AARTI = "eveningAarti", "Evening Aarti"
    SHAYAN = "shayan", "Shayan (night) Aarti"
    CLOSE = "close", "Temple closes"
    ALL_DAY = "allday", "Open all day"


class Temple(BaseModel):
    slug = models.SlugField(max_length=64, unique=True, help_text="Public identifier used in URLs, e.g. 'tirupati'.")

    # Localized content: {"en": "...", "hi": "...", "te": "...", "ta": "..."}
    name = models.JSONField(validators=[validate_localized_text])
    tag = models.JSONField(null=True, blank=True, validators=[validate_localized_text], help_text="Short popular name.")
    location = models.JSONField(validators=[validate_localized_text])
    description = models.JSONField(validators=[validate_localized_text])
    history = models.JSONField(validators=[validate_localized_text])
    festival_names = models.JSONField(default=dict, blank=True, validators=[validate_localized_list])

    deity = models.ForeignKey(Deity, on_delete=models.PROTECT, related_name="temples")
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="temples")
    architecture = models.ForeignKey(ArchitectureStyle, on_delete=models.PROTECT, related_name="temples")

    latitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-90), MaxValueValidator(90)])
    longitude = models.DecimalField(max_digits=9, decimal_places=6, validators=[MinValueValidator(-180), MaxValueValidator(180)])

    era_kind = models.CharField(max_length=8, choices=EraKind.choices)
    era_year = models.SmallIntegerField(null=True, blank=True, help_text="Negative for BCE.")
    era_circa = models.BooleanField(default=False)

    best_month_from = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])
    best_month_to = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(12)])

    airport = models.CharField(max_length=200, blank=True)
    railway = models.CharField(max_length=200, blank=True)
    dress_code = models.CharField(max_length=8, choices=DressCode.choices, default=DressCode.MODEST)
    website = models.URLField(blank=True)

    wiki_titles = models.JSONField(default=list, blank=True, validators=[validate_string_list])
    cover_image = models.URLField(blank=True, help_text="Overrides the Wikipedia photo lookup.")
    tint_from = models.CharField(max_length=7, validators=[hex_color_validator])
    tint_to = models.CharField(max_length=7, validators=[hex_color_validator])
    silhouette = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(2)])

    is_published = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "slug"]
        indexes = [
            models.Index(fields=["is_published", "sort_order"], name="temple_published_order_idx"),
            models.Index(fields=["deity", "region"], name="temple_deity_region_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(Q(era_kind="dated", era_year__isnull=False) | Q(era_kind="ancient", era_year__isnull=True)),
                name="temple_era_year_matches_kind",
            ),
            models.CheckConstraint(
                condition=Q(best_month_from__gte=1, best_month_from__lte=12, best_month_to__gte=1, best_month_to__lte=12),
                name="temple_best_months_range",
            ),
            models.CheckConstraint(condition=Q(silhouette__lte=2), name="temple_silhouette_range"),
            models.CheckConstraint(
                condition=Q(latitude__gte=-90, latitude__lte=90, longitude__gte=-180, longitude__lte=180),
                name="temple_coordinates_range",
            ),
        ]

    def __str__(self) -> str:
        return self.name.get("en", self.slug) if isinstance(self.name, dict) else self.slug


class OpeningWindow(models.Model):
    """A period the temple is open, in IST. Windows crossing midnight are stored as two windows."""

    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="opening_windows")
    opens_at = models.CharField(max_length=5, validators=[validate_clock_time])
    closes_at = models.CharField(max_length=5, validators=[validate_clock_time])
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["temple", "position"], name="opening_window_unique_position"),
            # Zero-padded HH:MM strings compare chronologically.
            models.CheckConstraint(condition=Q(opens_at__lt=models.F("closes_at")), name="opening_window_opens_before_close"),
        ]

    def __str__(self) -> str:
        return f"{self.opens_at}–{self.closes_at}"


class ScheduleEntry(models.Model):
    """A ritual / darshan slot shown on the temple page."""

    temple = models.ForeignKey(Temple, on_delete=models.CASCADE, related_name="schedule_entries")
    event = models.CharField(max_length=16, choices=ScheduleEvent.choices)
    time = models.CharField(max_length=40, help_text='Display text, e.g. "05:00 – 12:30".')
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position"]
        verbose_name_plural = "schedule entries"
        constraints = [models.UniqueConstraint(fields=["temple", "position"], name="schedule_entry_unique_position")]

    def __str__(self) -> str:
        return f"{self.get_event_display()} {self.time}"
