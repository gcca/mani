"""Admin interface for managing owners and expenses."""

import django.contrib.admin

from . import models


@django.contrib.admin.register(models.Owner)
class OwnerAdmin(django.contrib.admin.ModelAdmin):
    """Admin interface for managing owners."""

    list_display = ("id", "name", "created_at")
    ordering = ("-created_at",)


@django.contrib.admin.register(models.Expense)
class ExpenseAdmin(django.contrib.admin.ModelAdmin):
    """Admin interface for managing expenses."""

    list_display = (
        "id",
        "amount",
        "description",
        "emoji",
        "owner__name",
        "created_at",
    )
    ordering = ("-created_at",)
    search_fields = ("description", "owner__name")
    list_filter = ("owner__name", "created_at")
