from django.http import FileResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.viewsets import GenericViewSet

from apps.common.permissions import IsModerator, IsOwnerOrModerator
from apps.common.responses import success_response
from apps.common.serializers import ErrorResponseSerializer

from . import services
from .filters import ContactMessageFilter, SubmissionFilter
from .models import TempleSubmission
from .selectors import contact_messages, submissions_visible_to
from .serializers import (
    ContactMessageCreateSerializer,
    ContactMessageSerializer,
    SubmissionCreateSerializer,
    SubmissionReviewSerializer,
    SubmissionSerializer,
)

AUTH_ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer, 404: ErrorResponseSerializer}


class ThrottleCreateOnlyMixin:
    """Apply the view's `throttle_scope` only to anonymous-friendly creates."""

    def get_throttles(self):
        if self.action != "create":
            self.throttle_scope = None
        return super().get_throttles()


@extend_schema_view(
    list=extend_schema(summary="List submissions", description="Moderators see all; members see their own."),
    retrieve=extend_schema(summary="Get a submission", responses={200: SubmissionSerializer, **AUTH_ERRORS}),
)
@extend_schema(tags=["contributions"])
class SubmissionViewSet(
    ThrottleCreateOnlyMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, GenericViewSet
):
    serializer_class = SubmissionSerializer
    filterset_class = SubmissionFilter
    ordering_fields = ["created_at"]
    throttle_scope = "submissions"
    owner_field = "submitted_by"
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.action == "create":
            return [AllowAny()]
        if self.action == "review":
            return [IsModerator()]
        return [IsAuthenticated(), IsOwnerOrModerator()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # schema generation has no real user
            return TempleSubmission.objects.none()
        return submissions_visible_to(self.request.user)

    @extend_schema(
        summary="Suggest a temple",
        description="Open to everyone (rate limited). Send `multipart/form-data` to include photos. "
        "Name and email default to the signed-in user's.",
        request={"multipart/form-data": SubmissionCreateSerializer, "application/json": SubmissionCreateSerializer},
        responses={201: SubmissionSerializer, 400: ErrorResponseSerializer, 429: ErrorResponseSerializer},
    )
    def create(self, request, *args, **kwargs):
        payload = SubmissionCreateSerializer(data=request.data, context={"request": request})
        payload.is_valid(raise_exception=True)
        data = dict(payload.validated_data)
        photos = data.pop("photos", [])
        submission = services.submit_temple(data=data, photos=photos, user=request.user)
        return success_response(
            SubmissionSerializer(submission, context={"request": request}).data,
            "Thank you! Your submission will be reviewed by our editors.",
            status.HTTP_201_CREATED,
        )

    @extend_schema(
        summary="Approve or reject a submission (moderators)",
        request=SubmissionReviewSerializer,
        responses={200: SubmissionSerializer, 409: ErrorResponseSerializer, **AUTH_ERRORS},
    )
    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        submission = self.get_object()
        payload = SubmissionReviewSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        submission = services.review_submission(submission_id=submission.pk, reviewer=request.user, **payload.validated_data)
        return success_response(
            SubmissionSerializer(self.get_queryset().get(pk=submission.pk), context={"request": request}).data,
            f"Submission {submission.status}.",
        )

    @extend_schema(
        summary="Download a submission photo",
        parameters=[OpenApiParameter("photo_id", OpenApiTypes.UUID, OpenApiParameter.PATH)],
        responses={(200, "image/*"): OpenApiResponse(OpenApiTypes.BINARY), **AUTH_ERRORS},
    )
    @action(detail=True, methods=["get"], url_path=r"photos/(?P<photo_id>[0-9a-f-]{36})", url_name="photo")
    def photo(self, request, pk=None, photo_id=None):
        submission = self.get_object()  # enforces owner-or-moderator
        photo = submission.photos.filter(pk=photo_id).first()
        if photo is None:
            raise NotFound("Photo not found.")
        response = FileResponse(photo.image.open("rb"), content_type=photo.content_type)
        response["Cache-Control"] = "private, max-age=3600"
        response["X-Content-Type-Options"] = "nosniff"
        return response


@extend_schema_view(
    list=extend_schema(summary="List contact messages (moderators)"),
    retrieve=extend_schema(
        summary="Get a contact message (moderators)", responses={200: ContactMessageSerializer, **AUTH_ERRORS}
    ),
    partial_update=extend_schema(summary="Mark a contact message resolved / unresolved (moderators)"),
)
@extend_schema(tags=["contributions"])
class ContactMessageViewSet(
    ThrottleCreateOnlyMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    GenericViewSet,
):
    serializer_class = ContactMessageSerializer
    filterset_class = ContactMessageFilter
    ordering_fields = ["created_at"]
    throttle_scope = "contact"
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        return [AllowAny()] if self.action == "create" else [IsModerator()]

    def get_queryset(self):
        return contact_messages()

    @extend_schema(
        summary="Send a message to the editors",
        request=ContactMessageCreateSerializer,
        responses={201: None, 400: ErrorResponseSerializer, 429: ErrorResponseSerializer},
    )
    def create(self, request, *args, **kwargs):
        payload = ContactMessageCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.send_contact_message(data=payload.validated_data)
        # Echo nothing back: the message content is only readable by moderators.
        return success_response(message="Thank you — we will get back to you soon.", status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        resolved = serializer.validated_data.get("is_resolved", serializer.instance.is_resolved)
        serializer.instance = services.set_contact_message_resolved(
            message=serializer.instance, resolved=resolved, moderator=self.request.user
        )
