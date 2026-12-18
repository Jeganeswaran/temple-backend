import uuid
from pathlib import PurePath

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.common.models import BaseModel


class SubmissionStatus(models.TextChoices):
    PENDING = "pending", "Pending review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class TempleSubmission(BaseModel):
    """A temple suggested by a visitor, awaiting moderator review."""

    temple_name = models.CharField(max_length=200)
    city = models.CharField(max_length=120)
    state = models.CharField(max_length=120)
    deity = models.ForeignKey("temples.Deity", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    region = models.ForeignKey("temples.Region", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    description = models.TextField(max_length=5000)

    submitter_name = models.CharField(max_length=150)
    submitter_email = models.EmailField()
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="temple_submissions"
    )

    status = models.CharField(max_length=10, choices=SubmissionStatus.choices, default=SubmissionStatus.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True, max_length=2000)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-created_at"], name="submission_status_recent_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(status="pending", reviewed_at__isnull=True) | (~Q(status="pending") & Q(reviewed_at__isnull=False)),
                name="submission_reviewed_at_matches_status",
            )
        ]

    def __str__(self) -> str:
        return f"{self.temple_name} ({self.get_status_display()})"


def submission_photo_path(instance: "SubmissionPhoto", filename: str) -> str:
    # Never trust client filenames; keep only a sanitized extension.
    return f"submissions/{instance.submission_id}/{uuid.uuid4().hex}{PurePath(filename).suffix.lower()}"


class SubmissionPhoto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    submission = models.ForeignKey(TempleSubmission, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=submission_photo_path, width_field="width", height_field="height")
    width = models.PositiveIntegerField(null=True, editable=False)
    height = models.PositiveIntegerField(null=True, editable=False)
    content_type = models.CharField(max_length=32)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return self.image.name


class ContactSubject(models.TextChoices):
    GENERAL = "general", "General enquiry"
    CORRECTION = "correction", "Correction to a listing"
    PARTNERSHIP = "partnership", "Partnership"
    OTHER = "other", "Other"


class ContactMessage(BaseModel):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    subject = models.CharField(max_length=16, choices=ContactSubject.choices, default=ContactSubject.GENERAL)
    message = models.TextField(max_length=5000)
    is_resolved = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["is_resolved", "-created_at"], name="contact_resolved_recent_idx")]

    def __str__(self) -> str:
        return f"{self.get_subject_display()} from {self.email}"
