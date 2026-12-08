"""Rule amounts and spending per category, shared by envelopes, year plans
and the forecast."""

from django.db.models import Q, Sum

from transactions.models import Transaction

from . import utils
from .loan_bills import loan_lines as month_loan_lines
from .models import AMOUNT_KINDS, Bill, Category, CategoryLimit


YEARLY_KINDS = [Category.BudgetKind.YEARLY, Category.BudgetKind.TARGET]


def budgeted_categories():
    """Every category except tab groups and tabs, which aren't budgeted -
    see openspec/specs/repayment-tabs."""
    return Category.objects.filter(is_tab_group=False).exclude(parent__is_tab_group=True)


def spent_by_category(categories, start, end):
    """{category_id: net outflow} in [start, end)."""
    return {
        row["category_id"]: -row["total"]
        for row in Transaction.objects.filter(category__in=categories, date__gte=start, date__lt=end)
        .values("category_id")
        .annotate(total=Sum("amount_cents"))
    }


def default_in_effect(defaults, month):
    """The default limit row that applies in `month`: the one with the latest
    from_month on or before it, else the one from the start (null
    from_month), else None - a default applied from a month doesn't reach
    back before it. See openspec/specs/budgets, "A default limit applies
    from a month on"."""
    defaults = [d for d in defaults if d.month is None]
    if not defaults:
        return None
    started = [d for d in defaults if d.from_month is not None and d.from_month <= month]
    if started:
        return max(started, key=lambda d: d.from_month)
    return next((d for d in defaults if d.from_month is None), None)


def monthly_limits(period_start, loan_lines=None):
    """({category_id: limit}, ids with an override) for the month: its
    override, else the default. A category without either isn't in it. A
    Bills category's limit is the total of its bills that count in the
    month, so it is a budget like any limit - see openspec/specs/bill-budgets.
    A loan category's bills come from its loans (`loan_lines`, worked out
    here when not given)."""
    overrides, by_category = {}, {}
    limits = CategoryLimit.objects.filter(category__in=budgeted_categories(), category__budget_kind__in=AMOUNT_KINDS).filter(
        Q(month__isnull=True) | Q(month=period_start)
    )
    for limit in limits:
        if limit.month is None:
            by_category.setdefault(limit.category_id, []).append(limit)
        else:
            overrides[limit.category_id] = limit.limit_cents
    defaults = {}
    for category_id, rows in by_category.items():
        row = default_in_effect(rows, period_start)
        if row is not None:
            defaults[category_id] = row.limit_cents
    bills = (
        Bill.objects.filter(
            category__in=budgeted_categories(), category__budget_kind=Category.BudgetKind.BILLS, from_month__lte=period_start
        )
        .filter(Q(until_month__isnull=True) | Q(until_month__gte=period_start))
        .values("category_id")
        .annotate(total=Sum("amount_cents"))
    )
    bill_totals = {row["category_id"]: row["total"] for row in bills}
    if loan_lines is None:
        loan_lines = month_loan_lines(period_start, utils.today())
    for category_id, lines in loan_lines.items():
        bill_totals[category_id] = bill_totals.get(category_id, 0) + sum(line["amount_cents"] for line in lines)
    return {**defaults, **overrides, **bill_totals}, set(overrides)


def has_budget(category, limits):
    """Whether `category` has a budget that covers what's under it: a
    limit for the month, or a yearly kind whatever its figures that year."""
    return category.budget_kind in YEARLY_KINDS or category.id in limits


def subcategories_by_parent(categories):
    children = {}
    for category in categories:
        if category.parent_id is not None:
            children.setdefault(category.parent_id, []).append(category)
    return children


