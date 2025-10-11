"""Expense entry model definition."""

import django.db.models


class Owner(django.db.models.Model):
    """Owner model."""

    name = django.db.models.CharField(
        max_length=256, unique=True, help_text="Owner name"
    )
    created_at = django.db.models.DateTimeField(
        auto_now_add=True, help_text="Creation timestamp"
    )

    def __str__(self) -> str:
        return self.name


class Expense(django.db.models.Model):
    """Expense entry model."""

    amount = django.db.models.DecimalField(
        max_digits=10, decimal_places=2, help_text="Expense amount"
    )
    description = django.db.models.CharField(
        max_length=512, help_text="Expense description"
    )
    emoji = django.db.models.TextField(help_text="Expense emoji")
    owner = django.db.models.ForeignKey(
        Owner, on_delete=django.db.models.CASCADE, help_text="Expense owner"
    )
    entry = django.db.models.ForeignKey(
        "mani_hooks.Entry", on_delete=django.db.models.CASCADE
    )
    created_at = django.db.models.DateTimeField(
        auto_now_add=True, help_text="Creation timestamp"
    )
