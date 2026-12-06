"""Helpers for tests across apps."""

from .models import Category, CategoryLimit


def make_limit(**kwargs):
    """A CategoryLimit for a category that has no pot yet gives it the Top up
    to rule, as the budget editor does - see openspec/specs/budgets."""
    category = kwargs.get("category")
    if category is not None and category.budget_kind == Category.BudgetKind.NONE:
        category.budget_kind = Category.BudgetKind.TOP_UP
        category.save(update_fields=["budget_kind"])
    return CategoryLimit.objects.create(**kwargs)
