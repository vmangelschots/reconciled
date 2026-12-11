"""A parent covers its subcategories or groups them - see
openspec/specs/envelopes, "A parent covers its subcategories or groups them"
and "Make one pot or split it", and the design's decision 3.

Combining adds each subcategory's fills into the parent's fill of the same
month, so every balance sum is kept. Splitting leaves the fills where they
are; each subcategory's pot then counts its own spending since the start
month.
"""

from django.db.models import Sum

from .envelopes import outflow_by_category
from .models import NO_RULE_KINDS, BudgetSettings, Category, PotFill
from .reserves import clear_reserve

Kind = Category.BudgetKind


class CoverError(ValueError):
    """Why a parent can't be combined or split, for the user."""


def combine(parent):
    """Make `parent` one pot for its subcategories, moving their fills into
    its own."""
    if parent.parent_id is not None:
        raise CoverError("Only a top-level category can cover subcategories.")
    if parent.budget_kind == Kind.INCOME:
        raise CoverError(f"{parent.name} is Income, so it has no pot.")
    subs = list(parent.subcategories.all())
    with_rules = sorted(s.name for s in subs if s.budget_kind not in NO_RULE_KINDS)
    if with_rules:
        raise CoverError(f"Its subcategories {', '.join(with_rules)} have rules. Remove them first.")
    moving = PotFill.objects.filter(category__in=subs).values("month").annotate(total=Sum("amount_cents"))
    for row in moving:
        fill, _ = PotFill.objects.get_or_create(category=parent, month=row["month"], defaults={"amount_cents": 0})
        fill.amount_cents += row["total"]
        if fill.amount_cents == 0:
            fill.delete()
        else:
            fill.save(update_fields=["amount_cents"])
    PotFill.objects.filter(category__in=subs).delete()
    # Its subcategories spend from its pot now, so none is a reserve.
    for sub in subs:
        clear_reserve(sub)
    # Income subcategories under a parent that now covers them spend from it.
    parent.subcategories.filter(budget_kind=Kind.INCOME).update(budget_kind=Kind.MANUAL)
    if not parent.covers_subcategories:
        parent.covers_subcategories = True
        parent.save(update_fields=["covers_subcategories", "updated_at"])


def split_preview(parent):
    """[{category_id, category_name, balance_cents}] each pot will hold after
    splitting: the parent its fills minus its own spending, each subcategory
    minus its spending since the start month."""
    if not parent.covers_subcategories:
        raise CoverError(f"{parent.name} doesn't cover its subcategories.")
    start = BudgetSettings.load().start_month
    outflow = outflow_by_category(start) if start is not None else {}
    fills = (
        PotFill.objects.filter(category=parent, month__gte=start).aggregate(total=Sum("amount_cents"))["total"] or 0
        if start is not None else 0
    )
    result = [{"category_id": parent.id, "category_name": parent.name, "balance_cents": fills - outflow.get(parent.id, 0)}]
    for sub in parent.subcategories.order_by("name"):
        result.append({"category_id": sub.id, "category_name": sub.name, "balance_cents": -outflow.get(sub.id, 0)})
    return result


def split(parent):
    """Make `parent` group its subcategories, each its own pot. A parent
    with a rule can't: its rule covers them."""
    if not parent.covers_subcategories:
        raise CoverError(f"{parent.name} doesn't cover its subcategories.")
    if parent.budget_kind not in NO_RULE_KINDS:
        raise CoverError(f"{parent.name}'s rule covers its subcategories. Remove the rule first.")
    parent.covers_subcategories = False
    parent.save(update_fields=["covers_subcategories", "updated_at"])
