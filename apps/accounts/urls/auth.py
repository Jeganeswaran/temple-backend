from django.urls import path

from ..views import auth

urlpatterns = [
    path("register/", auth.RegisterView.as_view(), name="auth-register"),
    path("activate/", auth.ActivateView.as_view(), name="auth-activate"),
    path("activate/resend/", auth.ResendActivationView.as_view(), name="auth-activate-resend"),
    path("login/", auth.LoginView.as_view(), name="auth-login"),
    path("token/refresh/", auth.RefreshView.as_view(), name="auth-token-refresh"),
    path("logout/", auth.LogoutView.as_view(), name="auth-logout"),
    path("password/change/", auth.PasswordChangeView.as_view(), name="auth-password-change"),
    path("password/reset/", auth.PasswordResetRequestView.as_view(), name="auth-password-reset"),
    path("password/reset/confirm/", auth.PasswordResetConfirmView.as_view(), name="auth-password-reset-confirm"),
]
