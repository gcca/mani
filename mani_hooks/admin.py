"""Admin interface for managing settings."""

import typing

import django.contrib.admin

from . import models


@django.contrib.admin.register(models.Setting)
class SettingAdmin(django.contrib.admin.ModelAdmin):
    """Admin interface for managing settings."""

    list_display = (
        "id",
        "name",
        "telegram_bot_token_display",
        "xai_api_key_display",
        "xai_model",
        "entry_prompt_display",
        "action_key_display",
    )
    list_display_links = ("id", "name")
    list_filter = ("name",)
    ordering = ("name",)
    search_fields = (
        "name",
        "telegram_bot_token",
        "xai_api_key",
        "xai_model",
        "entry_prompt",
        "action_key",
    )

    def telegram_bot_token_display(self, obj: models.Setting) -> str:
        """Display a truncated version of the telegram bot token."""
        return f"{obj.telegram_bot_token[:10]}…"

    def xai_api_key_display(self, obj: models.Setting) -> str:
        """Display a truncated version of the XAI API key."""
        return f"{obj.xai_api_key[:10]}…"

    def entry_prompt_display(self, obj: models.Setting) -> str:
        """Display a truncated version of the entry prompt."""
        return f"{obj.entry_prompt[:320]}…"

    def action_key_display(self, obj: models.Setting) -> str:
        """Display a truncated version of the action key."""
        return f"{obj.action_key[:3]}…"

    typing.cast(typing.Any, telegram_bot_token_display).short_description = (
        "Telegram Bot Token"
    )
    typing.cast(typing.Any, xai_api_key_display).short_description = (
        "xAI API Key"
    )
    typing.cast(typing.Any, entry_prompt_display).short_description = (
        "Entry Prompt"
    )
    typing.cast(typing.Any, action_key_display).short_description = (
        "Action Key"
    )


@django.contrib.admin.register(models.FCDefinition)
class FCDefinitionAdmin(django.contrib.admin.ModelAdmin):
    """Admin interface for managing FC definitions."""

    list_display = ("id", "name", "description")
    list_display_links = ("id", "name")
    list_filter = ("name",)
    ordering = ("name",)
    search_fields = ("name", "description")


@django.contrib.admin.register(models.Entry)
class EntryAdmin(django.contrib.admin.ModelAdmin):
    """Admin interface for managing entries."""

    list_display = ("id", "created_at", "text")
    ordering = ("-created_at",)

    def text(self, obj: models.Entry) -> str:
        """Extract text from JSON data."""
        return obj.data.get("message", {}).get("text", "-")
