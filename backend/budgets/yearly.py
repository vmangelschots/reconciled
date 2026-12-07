"""Yearly and yearly-on-a-date budgets - see openspec/specs/yearly-budgets.

The date arithmetic is plain functions of dates and cents, so it can be
tested without the database.
"""

from datetime import date


def values_for_year(rows, year):
    """The YearlyBudget row that applies to `year`: the one with the
    largest from_year <= year, else the oldest, so a budget covers whole
    years whenever it was added. None when there are no rows."""
    rows = list(rows)
    if not rows:
        return None
    earlier = [r for r in rows if r.from_year <= year]
    if earlier:
        return max(earlier, key=lambda r: r.from_year)
    return min(rows, key=lambda r: r.from_year)


def budgeted_period(year, start_month):
    """(first day, last day) of the part of `year` that is budgeted, or
    None for a year before the start month's year."""
    if start_month is not None and year < start_month.year:
        return None
    first = start_month if start_month is not None and start_month.year == year else date(year, 1, 1)
    return first, date(year, 12, 31)


def prorated_cents(amount_cents, year, start_month):
    """The yearly amount for `year`: in the start month's year, the share
    of the months from the start month through December (the start month
    included), rounded down to the cent."""
    if start_month is not None and start_month.year == year:
        return amount_cents * (13 - start_month.month) // 12
    return amount_cents


def target_counts(due, start_month):
    """Whether a target due on `due` is expected at all: not before the
    start month, which also rules out every earlier year."""
    return start_month is None or due >= start_month


