from django.urls import path

from . import views as v

urlpatterns = [
    path("auth/csrf/", v.CsrfView.as_view(), name="auth-csrf"),
    path("auth/register/", v.RegisterView.as_view(), name="auth-register"),
    path("auth/verify-email/", v.VerifyEmailView.as_view(), name="auth-verify-email"),
    path("auth/verify-email/resend/", v.ResendVerificationView.as_view(), name="auth-verify-email-resend"),
    path("auth/options/", v.AuthOptionsView.as_view(), name="auth-options"),
    path("auth/login/", v.LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", v.RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", v.LogoutView.as_view(), name="auth-logout"),
    path("auth/password-reset/", v.PasswordResetRequestView.as_view(), name="auth-password-reset"),
    path("auth/password-reset/confirm/", v.PasswordResetConfirmView.as_view(), name="auth-password-reset-confirm"),
    path("me/", v.MeView.as_view(), name="me"),
    path("me/password/", v.ChangePasswordView.as_view(), name="me-password"),
    path("me/avatar/", v.MyAvatarView.as_view(), name="me-avatar"),
    path("users/<uuid:user_id>/avatar/", v.AvatarImageView.as_view(), name="user-avatar"),
    path("users/<uuid:user_id>/profile/", v.PublicProfileView.as_view(), name="user-profile"),
    path("users/", v.UserListView.as_view(), name="users"),
    path("users/<uuid:user_id>/", v.UserDetailView.as_view(), name="user-detail"),
    path("users/<uuid:user_id>/role/", v.UserRoleView.as_view(), name="user-role"),
    path("users/<uuid:user_id>/password-reset/", v.UserPasswordResetView.as_view(), name="user-password-reset"),
    path("users/<uuid:user_id>/status/", v.UserStatusView.as_view(), name="user-status"),
]
