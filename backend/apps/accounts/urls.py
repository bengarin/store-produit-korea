from django.urls import path

from . import views

urlpatterns = [
    path("csrf", views.CsrfView.as_view(), name="auth-csrf"),
    path("login", views.LoginView.as_view(), name="auth-login"),
    path("logout", views.LogoutView.as_view(), name="auth-logout"),
    path("me", views.MeView.as_view(), name="auth-me"),
    path("password", views.PasswordChangeView.as_view(), name="auth-password"),
    path("sessions/revoke", views.RevokeSessionsView.as_view(), name="auth-sessions-revoke"),
    path("api-tokens", views.ApiTokenListView.as_view(), name="auth-api-tokens"),
    path("api-tokens/<int:pk>/revoke", views.ApiTokenRevokeView.as_view(), name="auth-api-token-revoke"),
]
