"""Root URL configuration for the AI Resume Analyzer project."""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from analyzer.forms import StyledAuthenticationForm

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(
            authentication_form=StyledAuthenticationForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("analyzer.urls")),
]
