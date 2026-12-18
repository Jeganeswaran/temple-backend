from django.db import models

from apps.common.models import BaseModel
from apps.common.validators import validate_localized_text


class Festival(BaseModel):
    """A dated festival occurrence, optionally tied to the temple most associated with it."""

    slug = models.SlugField(max_length=80)
    date = models.DateField(db_index=True, help_text="Festival date (IST).")
    temple = models.ForeignKey("temples.Temple", on_delete=models.SET_NULL, null=True, blank=True, related_name="festival_events")
    name = models.JSONField(validators=[validate_localized_text])
    place = models.JSONField(validators=[validate_localized_text], help_text="Where / how it is celebrated.")

    class Meta:
        ordering = ["date", "slug"]
        constraints = [models.UniqueConstraint(fields=["date", "slug"], name="festival_unique_date_slug")]

    def __str__(self) -> str:
        return f"{self.date} {self.slug}"
