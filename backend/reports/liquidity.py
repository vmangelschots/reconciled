"""The Liquidity view's figures - see openspec/specs/liquidity-report and the
liquidity-report design.

Three parts: net worth at each month end with where its change came from and
what went into saving; free and earmarked money at each month end from the
start month on, with the reserves; and the current year's plan against its
income, with where free money is heading by December.
"""

from datetime import date

from budgets.envelopes import (
    fills_by_pot,
    money_split,
    month_end,
    month_end_splits,
    outflow_by_category,
    pot_of,
    reserves_of,
)
from budgets.models import BudgetSettings, Category
from budgets.plans import MONTHS, YEARLY_KINDS, current_budgets, current_plan_row, income_plan_cents
from budgets.reserves import reserve_figures, reserve_links
from budgets.summary import budgeted_categories
from budgets.utils import month_range

from .balances import month_end_balances
from .report import months_in
from .saving import saving_by_month

# Each month's change is split into these parts, which add up to it.
SOURCES = {
    "liquid": ("everyday", "savings"),
    "investments": ("investments",),
    "property": ("property",),
    "loans": ("loans",),
}


def _month_text(month):
    return month.strftime("%Y-%m")


def net_worth_months(start, end, today):
    """[{month, total_cents, change_cents, tiers, saving_cents}] for each
    month of the period, the current month at today. A month without a
    month end before it has no change."""
    history = {row["month"]: row for row in month_end_balances(today)}
    saving = saving_by_month(start, end)

    def tier_balances(row):
        return {t["tier"]: t["balance_cents"] for t in row["tiers"]} if row else {}

    result = []
    for month in months_in(start, end):
        row = history.get(_month_text(month))
        if row is None:
            continue
        before = history.get(_month_text(_previous(month)))
        now, then = tier_balances(row), tier_balances(before)
        result.append(
            {
                "month": row["month"],
                "total_cents": row["total_cents"],
                "change_cents": row["total_cents"] - before["total_cents"] if before else None,
                "tiers": (
                    {
                        source: sum(now.get(t, 0) - then.get(t, 0) for t in tiers)
                        for source, tiers in SOURCES.items()
                    }
                    if before
                    else None
                ),
                "saving_cents": saving.get(month, 0),
            }
        )
    return result


def _previous(month):
    return date(month.year - 1, 12, 1) if month.month == 1 else date(month.year, month.month - 1, 1)


def _reserve_list(reserves, balances, at):
    figures = reserve_figures(reserves, balances, at=at, links=reserve_links())
    return [
        {"category_id": r.id, "name": r.name, **figures[r.id]}
        for r in sorted(reserves, key=lambda r: r.name.lower())
    ]


def free_months(start_month, start, end, today, categories, mapping):
    """Free money per month end of the period from the start month on, the
    current month at today, and the reserves at the period's end."""
    reserves = reserves_of(categories, mapping)
    reserve_ids = {r.id for r in reserves}
    current = today.replace(day=1)
    months = [m for m in months_in(max(start, start_month), end) if m <= current]
    finished = month_end_splits(start_month, mapping, reserve_ids, [m for m in months if m < current])
    if current in months:
        finished[current] = money_split(start_month, mapping, reserve_ids)
    rows = [
        {"month": _month_text(m), **{k: v for k, v in finished[m].items() if k != "balances"}} for m in months
    ]
    last = months[-1] if months else None
    reserve_rows = []
    if last is not None:
        at = None if last == current else month_end(last)
        reserve_rows = _reserve_list(reserves, finished[last]["balances"], at)
    return {"start_month": _month_text(start_month), "months": rows, "reserves": reserve_rows}


def _spread(cents, months):
    """`cents` over `months` (1-12) as evenly as whole cents allow, the
    first months taking the remainder."""
    months = list(months)
    if not months:
        return {}
    share, rest = divmod(cents, len(months))
    return {m: share + (1 if i < rest else 0) for i, m in enumerate(months)}


def planned_fills(year, today, start_month, categories):
    """{month 1-12: planned fills} of the current year's plan, counting every
    pot once as the year plan does: a monthly or Bills budget by its month
    amounts, a Yearly amount spread over the year's budgeted months, a By
    date amount over the months up to its due month."""
    budgets = current_budgets(year, today)
    parents = {c.id: c.parent_id for c in categories}
    first = start_month.month if start_month is not None and start_month.year == year else 1
    result = dict.fromkeys(MONTHS, 0)
    for category_id, budget in budgets.items():
        if not budget.has_budget:
            continue
        parent = budgets.get(parents.get(category_id))
        if parent is not None and parent.has_budget:
            continue
        if budget.kind in YEARLY_KINDS:
            if budget.kind == Category.BudgetKind.TARGET and budget.due:
                due_month = int(budget.due.split("-")[0])
                span = range(first, due_month + 1) if due_month >= first else range(first, 13)
            else:
                span = range(first, 13)
            for m, cents in _spread(budget.year_cents, span).items():
                result[m] += cents
        else:
            for m in MONTHS:
                result[m] += budget.months[m - 1] or 0
    return result


def plan_part(start_month, today, categories, mapping, free_today):
    """This year's plan: each month's planned income and fills, and where
    free money is heading by December if the plan holds."""
    year = today.year
    plan = current_plan_row(year)
    lines = list(plan.income_lines.all()) if plan is not None else []
    fills = planned_fills(year, today, start_month, categories)
    income = {m: sum(income_plan_cents(line, [m]) for line in lines) for m in MONTHS}
    months = [
        {
            "month": f"{year}-{m:02d}",
            "income_cents": income[m] if lines else None,
            "fills_cents": fills[m],
            "difference_cents": income[m] - fills[m] if lines else None,
        }
        for m in MONTHS
    ]
    result = {"year": year, "has_income": bool(lines), "months": months, "heading_cents": None}
    if not lines:
        return result

    this = today.month
    this_month = today.replace(day=1)
    received = -sum(
        cents
        for category_id, cents in outflow_by_category(this_month, month_range(this_month)).items()
        if mapping.get(category_id, 0) is None
    )
    filled = sum(fills_by_pot(start_month, only=this_month).values()) if this_month >= start_month else 0
    heading = free_today + max(0, income[this] - received) - max(0, fills[this] - filled)
    heading += sum(income[m] - fills[m] for m in MONTHS if m > this)
    result["heading_cents"] = heading
    return result


def liquidity(start, end, today):
    """The Liquidity view for the months from `start` to `end`."""
    start_month = BudgetSettings.load().start_month
    result = {
        "months": [_month_text(m) for m in months_in(start, end)],
        "net_worth": net_worth_months(start, end, today),
        "free": None,
        "plan": None,
        "start_month": _month_text(start_month) if start_month else None,
    }
    if start_month is None:
        return result
    categories = list(budgeted_categories().select_related("parent"))
    mapping = pot_of(categories)
    if end >= start_month:
        result["free"] = free_months(start_month, start, end, today, categories, mapping)
    else:
        result["free"] = {"start_month": _month_text(start_month), "months": [], "reserves": []}
    reserve_ids = {r.id for r in reserves_of(categories, mapping)}
    free_today = money_split(start_month, mapping, reserve_ids)["free_cents"]
    result["plan"] = {**plan_part(start_month, today, categories, mapping, free_today), "free_cents": free_today}
    return result
