"""Writing fills: typing one, Autofill, Fill all, Undo and Move - see
openspec/specs/envelopes. A fill of 0 is no row. Every write is one
transaction, and nothing here keeps undo state: Fill all returns what it
changed, and Undo sends that back as a batch."""

from django.db import transaction

from .envelopes import has_pot, is_income, pot_months
from .models import BudgetSettings, Category, PotFill, YearlyBudget
from .yearly import values_for_year

Kind = Category.BudgetKind


class FillError(ValueError):
    """A fill that can't be written; the message says why for the user."""


def start_month():
    start = BudgetSettings.load().start_month
    if start is None:
        raise FillError("Envelopes haven't started yet. Choose a start month first.")
    return start


def check(category, month, start):
    if not has_pot(category):
        if is_income(category):
            raise FillError(f"{category.name} is Income, so it has no pot to fill.")
        raise FillError(f"{category.name} spends from {category.parent.name}'s pot. Fill that one.")
    if month < start:
        raise FillError(f"Envelopes start in {start:%B %Y}, so {month:%B %Y} can't be filled.")


def fill_of(category, month):
    fill = PotFill.objects.filter(category=category, month=month).first()
    return fill.amount_cents if fill else 0


def write(category, month, cents):
    if cents == 0:
        PotFill.objects.filter(category=category, month=month).delete()
    else:
        PotFill.objects.update_or_create(category=category, month=month, defaults={"amount_cents": cents})


def set_fill(category, month, cents):
    """Set a pot's fill for a month. Any amount, below zero too; the
    difference moves between the pot and To assign."""
    start = start_month()
    check(category, month, start)
    with transaction.atomic():
        write(category, month, cents)


def set_batch(fills):
    """Set several fills at once, all or nothing: [(category, month,
    cents)]. What Undo sends."""
    start = start_month()
    for category, month, _ in fills:
        check(category, month, start)
    with transaction.atomic():
        for category, month, cents in fills:
            write(category, month, cents)


def autofill(category, month):
    """Set a pot's fill to its rule's proposal. Returns the new fill."""
    start = start_month()
    check(category, month, start)
    pot = pot_months(month, start)[category.id]
    if category.budget_kind == Kind.MANUAL and not pot.below_proposal:
        # A pot without a rule only offers Autofill to bring it back to zero.
        raise FillError(f"{category.name} has no rule and isn't below zero, so there is nothing to fill.")
    if pot.proposal_cents is None:
        raise FillError(f"{category.name}'s rule has no amount to fill.")
    # The proposal is what the pot should get this month, whatever it
    # was filled already - see "Autofill again changes nothing".
    with transaction.atomic():
        write(category, month, pot.proposal_cents)
    return pot.proposal_cents


def fill_all(month):
    """Raise every fill below its proposal to the proposal, lowering none.
    Returns [{category_id, month, before_cents, after_cents}] for Undo."""
    start = start_month()
    if month < start:
        raise FillError(f"Envelopes start in {start:%B %Y}, so {month:%B %Y} can't be filled.")
    changed = []
    with transaction.atomic():
        for pot in pot_months(month, start).values():
            if pot.below_proposal:
                write(pot.category, month, pot.proposal_cents)
                changed.append(
                    {
                        "category_id": pot.category.id,
                        "month": month,
                        "before_cents": pot.filled_cents,
                        "after_cents": pot.proposal_cents,
                    }
                )
    return changed


def move(month, source, destination, cents, lower_yearly=False):
    """Move `cents` from `source`'s fill to `destination`'s (None: To
    assign) in one step. `lower_yearly` lowers a Yearly source's amount for
    the month's year by the same amount - see "Moving out of a yearly pot
    can lower its amount"."""
    start = start_month()
    check(source, month, start)
    if destination is not None:
        check(destination, month, start)
        if destination.id == source.id:
            raise FillError("Choose another pot to move to.")
    if cents <= 0:
        raise FillError("Move an amount above zero.")
    if lower_yearly and source.budget_kind != Kind.YEARLY:
        raise FillError("Only a yearly pot's amount can be lowered by a move.")
    with transaction.atomic():
        write(source, month, fill_of(source, month) - cents)
        if destination is not None:
            write(destination, month, fill_of(destination, month) + cents)
        if lower_yearly:
            current = values_for_year(source.yearly_budgets.all(), month.year)
            if current is None:
                raise FillError(f"{source.name} has no yearly amount to lower.")
            YearlyBudget.objects.update_or_create(
                category=source,
                from_year=month.year,
                defaults={
                    "amount_cents": max(0, current.amount_cents - cents),
                    "due_month": current.due_month,
                    "due_day": current.due_day,
                },
            )
