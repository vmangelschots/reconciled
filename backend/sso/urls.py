from django.urls import path

from . import views

urlpatterns = [
    path("auth/config/", views.ConfigView.as_view(), name="auth-config"),
    path("auth/sso/start/", views.StartView.as_view(), name="sso-start"),
    path("auth/sso/callback/", views.CallbackView.as_view(), name="sso-callback"),
]
