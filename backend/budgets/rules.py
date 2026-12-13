"""Fill rules: how much a pot should get in a month - see
openspec/specs/fill-rules.

Pure functions, so the spec's scenarios are table tests. `carry` is the pot's
balance at the end of the month before (0 in the start month). Proposals are
never below zero and round up to the cent, so a yearly amount is reached
exactly; the last month recalculates whatever is left.
"""

from dataclasses import dataclass
from datetime import date

from .models import Category

Kind = Category.BudgetKind


@dataclass(frozen=True)
class Rule:
    """A pot's rule for one month.

    amount_cents: the month's amount (Top up to, Add each month, Save up to),
        or the year's amount (Yearly, By date); None when it has none.
    cap_cents: Save up to's maximum.
    due_month, due_day: By date's due date, every year.
    payments_cents: Bills and loans - the month's bills or installments.
    full_year_cents: a pro-rated Yearly amount's whole year, else None.
    own_month: the month has its own amount, not the default.
    reduced_percent, reserve_id: set while a condition holds - amount_cents
        is then that percentage of the month's amount, kept in full_cents, and
        Save up to's cap_cents is not reduced. See "What a condition proposes".
        reserve_below_cents: how far the buffer was below its goal then.
    """

    kind: str
    amount_cents: int | None = None
    cap_cents: int | None = None
    due_month: int | None = None
    due_day: int | None = None
    payments_cents: int = 0
    full_year_cents: int | None = None
    own_month: bool = False
    reduced_percent: int | None = None
    reserve_id: int | None = None
    full_cents: int | None = None
    reserve_below_cents: int | None = None


def reduced(amount_cents, percent):
    """`percent` of `amount_cents`, rounded up to the cent."""
    return -(-amount_cents * percent // 100)


def _ceil_div(cents, months):
    return -(-cents // months)


def months_to_due(month, due_month):
    """Months from `month` through the next due month, both included. In
    the due month itself that is 1; after it, next year's due date counts."""
    if month.month <= due_month:
        return due_month - month.month + 1
    return 12 - month.month + due_month + 1


def proposal(rule, month, carry_cents=0, filled_before_in_year_cents=0, spent_cents=0):
    """The proposed fill for `month` in cents, or None when the rule
    proposes nothing (Income, or no amount set). A pot without a rule
    proposes what brings it back to zero: the month's spending minus what
    carried in - see "No rule"."""
    kind = rule.kind
    if kind == Kind.INCOME:
        return None
    if kind == Kind.MANUAL:
        return max(0, spent_cents - carry_cents)
    if kind == Kind.BILLS:
        return max(0, rule.payments_cents - carry_cents)
    amount = rule.amount_cents
    if amount is None:
        return None
    if kind == Kind.TOP_UP:
        return max(0, amount - carry_cents)
    if kind == Kind.ADD_MONTHLY:
        return max(0, amount)
    if kind == Kind.SAVE_UP:
        room = (rule.cap_cents if rule.cap_cents is not None else amount) - carry_cents
        return max(0, min(amount, room))
    if kind == Kind.YEARLY:
        return max(0, _ceil_div(amount - filled_before_in_year_cents, 13 - month.month))
    if kind == Kind.TARGET:
        return max(0, _ceil_div(amount - carry_cents, months_to_due(month, rule.due_month or 12)))
    raise ValueError(f"Unknown rule {kind!r}")


def summary(rule):
    """A short caption for the rule, as the Budgets page and the MCP tool
    show it, e.g. "Top up to €800.00"."""
    def euros(cents):
        return f"€{cents / 100:,.2f}"

    kind = rule.kind
    if kind == Kind.MANUAL:
        return "No rule"
    if kind == Kind.BILLS:
        return f"Bills {euros(rule.payments_cents)}"
    if rule.amount_cents is None:
        return ""
    if kind == Kind.TOP_UP:
        return f"Top up to {euros(rule.amount_cents)}"
    if kind == Kind.ADD_MONTHLY:
        return f"Add {euros(rule.amount_cents)} each month"
    if kind == Kind.SAVE_UP:
        return f"Save {euros(rule.amount_cents)} a month up to {euros(rule.cap_cents or 0)}"
    if kind == Kind.YEARLY:
        return f"{euros(rule.amount_cents)} a year"
    if kind == Kind.TARGET:
        due = date(2000, rule.due_month or 12, rule.due_day or 1)
        return f"{euros(rule.amount_cents)} by {due.day} {due:%b}"
    return ""
