from django.core.validators import MinValueValidator
from django.db import models

from apps.common.models import BaseModel
from apps.common.validators import hex_color_validator, validate_localized_text, validate_string_list

from .temple import Temple


class TempleGroup(BaseModel):
    """A sacred temple group or yatra circuit, e.g. the 12 Jyotirlingas."""

    slug = models.SlugField(max_length=64, unique=True)
    name = models.JSONField(validators=[validate_localized_text])
    total = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)], help_text="Temples in the traditional group.")
    members = models.ManyToManyField(Temple, related_name="groups", blank=True, help_text="Members listed in the directory.")
    wiki_titles = models.JSONField(default=list, blank=True, validators=[validate_string_list])
    tint_from = models.CharField(max_length=7, validators=[hex_color_validator])
    tint_to = models.CharField(max_length=7, validators=[hex_color_validator])
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "slug"]
        constraints = [models.CheckConstraint(condition=models.Q(total__gte=1), name="temple_group_total_positive")]

    def __str__(self) -> str:
        return self.name.get("en", self.slug) if isinstance(self.name, dict) else self.slug
