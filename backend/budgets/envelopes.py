"""Envelopes: pots, their balances and To assign - see openspec/specs/envelopes
and the design of the envelope-budgeting change (decisions 2, 3 and 6).

Nothing here is stored except the fills. A pot's balance at the end of a
month is its fills from the start month through that month minus the net
outflow of the categories that spend from it over the same span. To assign is
the budget accounts' money minus every pot's balance (all fills, later months
included) minus the money waiting for a category, so every euro is in exactly
one of the three by construction.
"""

from dataclasses import dataclass, field
from datetime import date

from django.db.models import Sum

from accounts.models import Account, TYPE_TIERS
from transactions.models import Transaction

from .models import Category, CategoryLimit, PotFill, YearlyBudget
from .rules import Rule, proposal
from .summary import budgeted_categories, default_in_effect, monthly_limits
from .utils import month_range
from .yearly import prorated_cents, values_for_year

Kind = Category.BudgetKind
BUDGET_TIERS = {"everyday", "savings"}
BUDGET_TYPES = [t for t, tier in TYPE_TIERS.items() if tier in BUDGET_TIERS]


def previous_month(month):
    return date(month.year - 1, 12, 1) if month.month == 1 else date(month.year, month.month - 1, 1)


def month_end(month):
    """The last day of `month`."""
    return date.fromordinal(month_range(month).toordinal() - 1)


# --- Which pot a category spends from ---------------------------------------


def has_pot(category):
    return category.budget_kind != Kind.NONE


def pot_categories():
    """The categories that have a pot, tabs and tab groups never."""
    return budgeted_categories().exclude(budget_kind=Kind.NONE)


def pot_of(categories):
    """{category id: id of the pot it spends from, or None for To assign}:
    its own pot, else its parent's - see "Which pot a category spends
    from"."""
    by_id = {c.id: c for c in categories}
    mapping = {}
    for category in categories:
        if has_pot(category):
            mapping[category.id] = category.id
            continue
        parent = by_id.get(category.parent_id)
        mapping[category.id] = parent.id if parent is not None and has_pot(parent) else None
    return mapping


# --- Money --------------------------------------------------------------------


def budget_accounts():
    """Everyday and Savings accounts, archived ones included, never the
    off-bank account - see "Budget accounts"."""
    return Account.objects.filter(account_type__in=BUDGET_TYPES, is_off_bank=False)


def budget_money(at=None):
    """The budget accounts' money, at the end of `at` or with every row."""
    accounts = budget_accounts()
    starting = accounts.aggregate(total=Sum("starting_balance_cents"))["total"] or 0
    rows = Transaction.objects.ledger_rows().filter(account__in=accounts)
    if at is not None:
        rows = rows.filter(date__lte=at)
    return starting + (rows.aggregate(total=Sum("amount_cents"))["total"] or 0)


def waiting(start, at=None):
    """The net flow of uncategorized rows in the budget accounts from the
    start month on: no transfers, no value adjustments, no split
    transactions themselves (their parts count) - see "Money waiting for a
    category"."""
    rows = (
        Transaction.objects.counted_rows()
        .excluding_adjustments()
        .filter(
            account__in=budget_accounts(), category__isnull=True, transfer_counterpart__isnull=True, date__gte=start
        )
    )
    if at is not None:
        rows = rows.filter(date__lte=at)
    return rows.aggregate(total=Sum("amount_cents"))["total"] or 0


def outflow_by_category(start, end=None):
    """{category id: net outflow} of rows dated in [start, end), every row
    from `start` on when `end` is None. Covered entries count: their pot
    paid, and repaying the tab comes out of To assign."""
    rows = Transaction.objects.counted_rows().excluding_adjustments().filter(category__isnull=False, date__gte=start)
    if end is not None:
        rows = rows.filter(date__lt=end)
    return {r["category_id"]: -r["total"] for r in rows.values("category_id").annotate(total=Sum("amount_cents"))}


def outflow_by_pot(mapping, start, end=None):
    result = {}
    for category_id, cents in outflow_by_category(start, end).items():
        pot = mapping.get(category_id)
        if pot is not None:
            result[pot] = result.get(pot, 0) + cents
    return result


def fills_by_pot(start, through=None, before=None, only=None):
    """{pot id: summed fills} from `start`, through month `through` or
    before month `before`, or of month `only`."""
    fills = PotFill.objects.filter(month__gte=start)
    if through is not None:
        fills = fills.filter(month__lte=through)
    if before is not None:
        fills = fills.filter(month__lt=before)
    if only is not None:
        fills = fills.filter(month=only)
    return {r["category_id"]: r["total"] for r in fills.values("category_id").annotate(total=Sum("amount_cents"))}


def _subtract(a, b):
    return {k: a.get(k, 0) - b.get(k, 0) for k in set(a) | set(b)}


def balances_at(mapping, start, month):
    """{pot id: balance} at the end of `month`: fills through it minus
    outflow through its last day. Empty before the start month."""
    if month < start:
        return {}
    return _subtract(fills_by_pot(start, through=month), outflow_by_pot(mapping, start, month_range(month)))


def to_assign(start, mapping=None):
    """Today's To assign: every fill counts, later months included, so
    filling next month early lowers it straight away."""
    mapping = mapping if mapping is not None else pot_of(list(budgeted_categories()))
    pots = _subtract(fills_by_pot(start), outflow_by_pot(mapping, start))
    return budget_money() - sum(pots.values()) - waiting(start)


def to_assign_at(start, month, mapping=None):
    """To assign at the end of `month`, from fills through that month only -
    what the shortfall at a month-end is worked out from."""
    mapping = mapping if mapping is not None else pot_of(list(budgeted_categories()))
    end = month_end(month)
    pots = balances_at(mapping, start, month)
    return budget_money(end) - sum(pots.values()) - waiting(start, end)


# --- Rules --------------------------------------------------------------------


def rules_for(pots, month, start, loan_lines=None):
    """{pot id: Rule} for `month`. A yearly amount in the start month's
    year is the share from the start month through December."""
    amounts, _ = monthly_limits(month, loan_lines)
    caps = {}
    save_up = [p.id for p in pots if p.budget_kind == Kind.SAVE_UP]
    defaults = {}
    for limit in CategoryLimit.objects.filter(category_id__in=save_up, month__isnull=True):
        defaults.setdefault(limit.category_id, []).append(limit)
    for category_id, rows in defaults.items():
        row = default_in_effect(rows, month)
        caps[category_id] = row.cap_cents if row is not None else None
    yearly = {}
    for row in YearlyBudget.objects.filter(category__in=[p for p in pots if p.budget_kind in (Kind.YEARLY, Kind.TARGET)]):
        yearly.setdefault(row.category_id, []).append(row)

    rules = {}
    for pot in pots:
        kind = pot.budget_kind
        if kind == Kind.BILLS:
            rules[pot.id] = Rule(kind, payments_cents=amounts.get(pot.id, 0))
        elif kind in (Kind.YEARLY, Kind.TARGET):
            row = values_for_year(yearly.get(pot.id, []), month.year)
            if row is None:
                rules[pot.id] = Rule(kind)
            else:
                amount = prorated_cents(row.amount_cents, month.year, start) if kind == Kind.YEARLY else row.amount_cents
                rules[pot.id] = Rule(
                    kind, amount_cents=amount, due_month=row.due_month, due_day=row.due_day
                )
        elif kind == Kind.MANUAL:
            rules[pot.id] = Rule(kind)
        else:
            rules[pot.id] = Rule(kind, amount_cents=amounts.get(pot.id), cap_cents=caps.get(pot.id))
    return rules


# --- A month ------------------------------------------------------------------


@dataclass
class PotMonth:
    """One pot in one month."""

    category: Category
    rule: Rule
    filled_cents: int
    spent_cents: int
    carry_cents: int
    available_cents: int
    proposal_cents: int | None
    spenders: list = field(default_factory=list)

    @property
    def below_proposal(self):
        return self.proposal_cents is not None and self.filled_cents < self.proposal_cents


def pot_months(month, start, loan_lines=None):
    """{pot id: PotMonth} for `month` (on or after the start month)."""
    categories = list(budgeted_categories().select_related("parent"))
    mapping = pot_of(categories)
    pots = [c for c in categories if has_pot(c)]
    rules = rules_for(pots, month, start, loan_lines)
    before = previous_month(month)
    carry = balances_at(mapping, start, before)
    filled = fills_by_pot(start, only=month)
    spent = outflow_by_pot(mapping, month, month_range(month))
    year_start = max(start, date(month.year, 1, 1))
    filled_in_year = fills_by_pot(year_start, before=month)

    result = {}
    for pot in pots:
        carry_cents = carry.get(pot.id, 0)
        filled_cents = filled.get(pot.id, 0)
        spent_cents = spent.get(pot.id, 0)
        result[pot.id] = PotMonth(
            category=pot,
            rule=rules[pot.id],
            filled_cents=filled_cents,
            spent_cents=spent_cents,
            carry_cents=carry_cents,
            available_cents=carry_cents + filled_cents - spent_cents,
            proposal_cents=proposal(rules[pot.id], month, carry_cents, filled_in_year.get(pot.id, 0)),
            spenders=[c.id for c in categories if mapping[c.id] == pot.id and c.id != pot.id],
        )
    return result

