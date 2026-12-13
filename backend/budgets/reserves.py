"""Buffer pots and the money they hold - see openspec/specs/envelopes, "Buffer
pots" and "A buffer below its goal".

A buffer (stored as `Category.is_reserve`) is a pot whose money is kept aside
rather than spent, like the household's emergency money. It counts as buffer
money. Its goal is its rule's maximum in a month: Save up to's "up to", or
Top up to's amount. Its total is its own balance.
"""

from .models import BUFFER_KINDS, CategoryLimit
from .summary import default_in_effect


def clear_reserve(category, save=True):
    """Make `category` an ordinary pot again. Its rule, fills and balance
    stay, and the pots that filled less while it was below its goal fill
    their full amount again."""
    from .conditions import drop_conditions_on

    drop_conditions_on(category)
    if category.is_reserve:
        category.is_reserve = False
        if save:
            category.save(update_fields=["is_reserve", "updated_at"])


def buffer_goals(buffers, month):
    """{buffer id: goal} in `month`: Save up to's maximum, or Top up to's
    amount (a month's own amount included); 0 without one."""
    ids = [b.id for b in buffers if b.budget_kind in BUFFER_KINDS]
    defaults, own = {}, {}
    for limit in CategoryLimit.objects.filter(category_id__in=ids):
        if limit.month is None:
            defaults.setdefault(limit.category_id, []).append(limit)
        elif limit.month == month:
            own[limit.category_id] = limit.limit_cents
    goals = {}
    for buffer in buffers:
        row = default_in_effect(defaults.get(buffer.id, []), month)
        if buffer.budget_kind == buffer.BudgetKind.SAVE_UP:
            goal = row.cap_cents if row is not None else None
        elif buffer.budget_kind == buffer.BudgetKind.TOP_UP:
            goal = own.get(buffer.id, row.limit_cents if row is not None else None)
        else:
            goal = None
        goals[buffer.id] = goal or 0
    return goals


def reserve_figures(buffers, balances, month):
    """{buffer id: {goal_cents, total_cents, below_cents}} for the buffers in
    `buffers`, with `balances` their pot balances and `month` the month whose
    goal applies: below is how far the balance is under the goal."""
    goals = buffer_goals(buffers, month)
    result = {}
    for buffer in buffers:
        total = balances.get(buffer.id, 0)
        goal = goals[buffer.id]
        result[buffer.id] = {"goal_cents": goal, "total_cents": total, "below_cents": max(0, goal - total)}
    return result
