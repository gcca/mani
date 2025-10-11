"""mani_hooks URL Configuration."""

import django.urls

from . import views

app_name = "mani_hooks"  # pylint: disable=invalid-name

urlpatterns = (
    django.urls.path(
        "entry/", views.TelegramWebhookAPIView.as_view(), name="entry"
    ),
    django.urls.path(
        "setup/", views.TelegramSetupAPIView.as_view(), name="setup"
    ),
)
