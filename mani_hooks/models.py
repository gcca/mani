"""mani_hooks models."""

import django.db.models


class Entry(django.db.models.Model):
    """User/contact entry message."""

    data = django.db.models.JSONField(help_text="Update object payload")
    created_at = django.db.models.DateTimeField(
        auto_now_add=True, help_text="Creation timestamp"
    )


class FCDefinition(django.db.models.Model):
    """FC definition for list."""

    name = django.db.models.CharField(
        max_length=255, unique=True, help_text="FC name"
    )
    description = django.db.models.TextField(help_text="FC description")


class Setting(django.db.models.Model):
    """Hooks setting profile."""

    name = django.db.models.CharField(
        max_length=255, unique=True, help_text="Setting profile name"
    )
    telegram_bot_token = django.db.models.TextField(
        help_text="Telegram bot token for sending messages"
    )
    xai_api_key = django.db.models.TextField(
        help_text="API key for accessing the XAI service"
    )
    xai_model = django.db.models.TextField(
        help_text="Model name for the XAI service"
    )
    entry_prompt = django.db.models.TextField(
        help_text="Prompt template for processing entries"
    )
    action_key = django.db.models.TextField(
        help_text="Key to trigger specific actions"
    )
