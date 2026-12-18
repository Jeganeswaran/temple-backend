from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import IsAuthenticated

from apps.common.serializers import ErrorResponseSerializer

from ..serializers.profile import UserProfileSerializer
from ..services.profile import update_profile


@extend_schema_view(get=extend_schema(summary="Get my profile"), patch=extend_schema(summary="Update my profile"))
@extend_schema(tags=["accounts"], responses={200: UserProfileSerializer, 401: ErrorResponseSerializer})
class MeView(RetrieveUpdateAPIView):
    """The authenticated user's profile."""

    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user

    def perform_update(self, serializer):
        serializer.instance = update_profile(user=self.request.user, **serializer.validated_data)
