from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.common.responses import success_response
from apps.common.serializers import ErrorResponseSerializer

from ..serializers.auth import (
    EmailSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    RefreshTokenSerializer,
    RegisterSerializer,
    TokenPairSerializer,
    UidTokenSerializer,
)
from ..serializers.profile import UserProfileSerializer
from ..services import auth as auth_services

ERRORS = {400: ErrorResponseSerializer, 429: ErrorResponseSerializer}


class PublicAuthView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_scope = "auth"


@extend_schema(tags=["auth"])
class RegisterView(PublicAuthView):
    @extend_schema(
        summary="Register a new account",
        description="Creates an inactive account and emails an activation link.",
        request=RegisterSerializer,
        responses={201: UserProfileSerializer, 409: ErrorResponseSerializer, **ERRORS},
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = auth_services.register_user(**serializer.validated_data)
        return success_response(
            UserProfileSerializer(user).data,
            "Account created. Check your email to activate it.",
            status.HTTP_201_CREATED,
        )


@extend_schema(tags=["auth"])
class ActivateView(PublicAuthView):
    @extend_schema(
        summary="Activate an account from the emailed link", request=UidTokenSerializer, responses={200: None, **ERRORS}
    )
    def post(self, request):
        serializer = UidTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        auth_services.activate_user(**serializer.validated_data)
        return success_response(message="Account activated. You can now sign in.")


@extend_schema(tags=["auth"])
class ResendActivationView(PublicAuthView):
    throttle_scope = "password_reset"

    @extend_schema(summary="Resend the activation email", request=EmailSerializer, responses={200: None, **ERRORS})
    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        auth_services.resend_activation(**serializer.validated_data)
        return success_response(message="If the account exists and is not yet active, an activation email is on its way.")


@extend_schema(
    tags=["auth"],
    summary="Log in with email and password",
    responses={200: TokenPairSerializer, 401: ErrorResponseSerializer, **ERRORS},
)
class LoginView(TokenObtainPairView):
    throttle_scope = "auth"


@extend_schema(
    tags=["auth"],
    summary="Exchange a refresh token for a new token pair",
    description="Refresh tokens rotate: the submitted token is revoked and a new one is returned.",
    responses={200: TokenPairSerializer, 401: ErrorResponseSerializer, **ERRORS},
)
class RefreshView(TokenRefreshView):
    throttle_scope = "auth"


@extend_schema(tags=["auth"])
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Revoke a refresh token",
        request=RefreshTokenSerializer,
        responses={200: None, 401: ErrorResponseSerializer, **ERRORS},
    )
    def post(self, request):
        serializer = RefreshTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        auth_services.logout(refresh_token=serializer.validated_data["refresh"])
        return success_response(message="Logged out.")


@extend_schema(tags=["auth"])
class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    @extend_schema(
        summary="Change password",
        description="Also revokes every refresh token, signing the user out on other devices.",
        request=PasswordChangeSerializer,
        responses={200: None, 401: ErrorResponseSerializer, **ERRORS},
    )
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        auth_services.change_password(user=request.user, **serializer.validated_data)
        return success_response(message="Password changed. Please sign in again on your other devices.")


@extend_schema(tags=["auth"])
class PasswordResetRequestView(PublicAuthView):
    throttle_scope = "password_reset"

    @extend_schema(summary="Email a password-reset link", request=EmailSerializer, responses={200: None, **ERRORS})
    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        auth_services.request_password_reset(**serializer.validated_data)
        return success_response(message="If an account exists for this email, a reset link is on its way.")


@extend_schema(tags=["auth"])
class PasswordResetConfirmView(PublicAuthView):
    @extend_schema(
        summary="Set a new password from the emailed link",
        request=PasswordResetConfirmSerializer,
        responses={200: None, **ERRORS},
    )
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        auth_services.reset_password(**serializer.validated_data)
        return success_response(message="Password reset. You can now sign in.")
