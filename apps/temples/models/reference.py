"""Small, rarely-changing lookup tables. `code` is the stable public identifier used by the frontend."""

from django.db import models

from apps.common.models import TimeStampedModel
from apps.common.validators import validate_localized_text


class ReferenceModel(TimeStampedModel):
    code = models.CharField(max_length=32, unique=True)
    label = models.JSONField(validators=[validate_localized_text], help_text='{"en": "...", "hi": "...", ...}')
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["sort_order", "code"]

    def __str__(self) -> str:
        return self.label.get("en", self.code) if isinstance(self.label, dict) else self.code


class Deity(ReferenceModel):
    icon = models.CharField(max_length=16, blank=True)

    class Meta(ReferenceModel.Meta):
        verbose_name_plural = "deities"


class Region(ReferenceModel):
    representative_temple = models.ForeignKey(
        "temples.Temple",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Temple whose photo represents the region.",
    )


class ArchitectureStyle(ReferenceModel):
    pass
