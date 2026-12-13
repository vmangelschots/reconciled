"""Reserve pots and the money they hold - see openspec/specs/envelopes,
"Reserve pots", "A reserve's linked accounts" and "A reserve below its goal".

A reserve is a pot whose money counts as free money, like the household
buffer. Its total is its own balance plus the value of the off-budget accounts
linked to it, such as a bond in an Investments account, held against its goal.
"""

from django.db.models import Sum

from accounts.models import BUDGET_TYPES, Account
from transactions.models import Transaction

from .models import ReserveAccount


def clear_reserve(category, save=True):
    """Make `category` an ordinary pot again: no goal and no linked accounts.
    Its rule, fills and balance stay, and the pots that filled less while it
    was below its goal fill their full amount again."""
    from .conditions import drop_conditions_on

    drop_conditions_on(category)
    ReserveAccount.objects.filter(category=category).delete()
    if category.is_reserve or category.reserve_goal_cents is not None:
        category.is_reserve = False
        category.reserve_goal_cents = None
        if save:
            category.save(update_fields=["is_reserve", "reserve_goal_cents", "updated_at"])


def linkable_accounts():
    """Accounts a reserve can count: active ones outside the budget
    accounts, never the off-bank account."""
    return Account.objects.visible().filter(archived=False).exclude(account_type__in=BUDGET_TYPES)


def account_values(account_ids, at=None):
    """{account id: value} at the end of `at`, or today: the starting balance
    plus every ledger row, value adjustments included."""
    accounts = Account.objects.filter(id__in=account_ids)
    values = {a.id: a.starting_balance_cents for a in accounts}
    rows = Transaction.objects.ledger_rows().filter(account_id__in=account_ids)
    if at is not None:
        rows = rows.filter(date__lte=at)
    for row in rows.values("account_id").annotate(total=Sum("amount_cents")):
        values[row["account_id"]] = values.get(row["account_id"], 0) + row["total"]
    return values


def reserve_links():
    """{reserve id: [Account]} of the links that count: active off-budget
    accounts only, whatever was linked before."""
    result = {}
    links = (
        ReserveAccount.objects.filter(category__is_reserve=True, account__in=linkable_accounts())
        .select_related("account")
        .order_by("account__name", "id")
    )
    for link in links:
        result.setdefault(link.category_id, []).append(link.account)
    return result


def reserve_figures(reserves, balances, at=None, links=None):
    """{reserve id: {goal_cents, total_cents, below_cents, accounts}} for the
    reserve categories in `reserves`, with `balances` their pot balances at
    the same moment: the total is the balance plus the linked accounts'
    values, below is how far it is under the goal."""
    links = links if links is not None else reserve_links()
    ids = [a.id for r in reserves for a in links.get(r.id, [])]
    values = account_values(ids, at) if ids else {}
    result = {}
    for reserve in reserves:
        accounts = [
            {"account_id": a.id, "name": a.name, "value_cents": values.get(a.id, 0)} for a in links.get(reserve.id, [])
        ]
        total = balances.get(reserve.id, 0) + sum(a["value_cents"] for a in accounts)
        goal = reserve.reserve_goal_cents or 0
        result[reserve.id] = {
            "goal_cents": goal,
            "total_cents": total,
            "below_cents": max(0, goal - total),
            "accounts": accounts,
        }
    return result
