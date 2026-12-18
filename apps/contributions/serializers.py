from django.conf import settings
from django.urls import reverse
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.temples.models import Deity, Region

from .images import InvalidImage, sanitize_image
from .models import ContactMessage, SubmissionPhoto, SubmissionStatus, TempleSubmission


class SubmissionCreateSerializer(serializers.Serializer):
    temple_name = serializers.CharField(max_length=200)
    city = serializers.CharField(max_length=120)
    state = serializers.CharField(max_length=120)
    deity = serializers.SlugRelatedField(slug_field="code", queryset=Deity.objects.all(), required=False, allow_null=True)
    region = serializers.SlugRelatedField(slug_field="code", queryset=Region.objects.all(), required=False, allow_null=True)
    description = serializers.CharField(max_length=5000)
    submitter_name = serializers.CharField(max_length=150, required=False)
    submitter_email = serializers.EmailField(required=False)
    photos = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        write_only=True,
        max_length=settings.SUBMISSION_MAX_PHOTOS,
        help_text=f"Up to {settings.SUBMISSION_MAX_PHOTOS} JPEG/PNG/WebP images, 5 MB each.",
    )

    def validate_photos(self, uploads):
        sanitized = []
        for upload in uploads:
            try:
                sanitized.append(sanitize_image(upload))
            except InvalidImage as exc:
                raise serializers.ValidationError(f"{upload.name}: {exc}") from exc
        return sanitized

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.is_authenticated:
            missing = {f: "This field is required." for f in ("submitter_name", "submitter_email") if not attrs.get(f)}
            if missing:
                raise serializers.ValidationError(missing)
        return attrs


class SubmissionPhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = SubmissionPhoto
        fields = ["id", "url", "width", "height", "content_type"]

    @extend_schema_field(serializers.CharField())
    def get_url(self, obj) -> str:
        path = reverse("v1:submission-photo", kwargs={"pk": obj.submission_id, "photo_id": obj.id})
        request = self.context.get("request")
        return request.build_absolute_uri(path) if request else path


class SubmissionSerializer(serializers.ModelSerializer):
    deity = serializers.SlugRelatedField(slug_field="code", read_only=True)
    region = serializers.SlugRelatedField(slug_field="code", read_only=True)
    photos = SubmissionPhotoSerializer(many=True, read_only=True)
    reviewed_by = serializers.EmailField(source="reviewed_by.email", read_only=True, allow_null=True, default=None)

    class Meta:
        model = TempleSubmission
        fields = [
            "id",
            "status",
            "temple_name",
            "city",
            "state",
            "deity",
            "region",
            "description",
            "submitter_name",
            "submitter_email",
            "photos",
            "review_notes",
            "reviewed_by",
            "reviewed_at",
            "created_at",
        ]
        read_only_fields = fields


class SubmissionReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=[SubmissionStatus.APPROVED, SubmissionStatus.REJECTED])
    notes = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")


class ContactMessageCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]


class ContactMessageSerializer(serializers.ModelSerializer):
    resolved_by = serializers.EmailField(source="resolved_by.email", read_only=True, allow_null=True, default=None)

    class Meta:
        model = ContactMessage
        fields = ["id", "name", "email", "subject", "message", "is_resolved", "resolved_by", "resolved_at", "created_at"]
        read_only_fields = ["id", "name", "email", "subject", "message", "resolved_by", "resolved_at", "created_at"]
