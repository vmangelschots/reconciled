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
from django.db.models.functions import TruncMonth

from accounts.models import BUDGET_TYPES, Account
from transactions.models import Transaction

from .attention import attention_bills
from .bills import bill_rows, due_date
from .loan_bills import loan_lines as month_loan_lines
from .reserves import reserve_figures
from .models import BudgetSettings, Category, CategoryLimit, PotFill, YearlyBudget
from .rules import Rule, proposal, reduced
from .summary import budgeted_categories, default_in_effect, monthly_limits, subcategories_by_parent
from .utils import month_range
from .yearly import prorated_cents, values_for_year

Kind = Category.BudgetKind


def previous_month(month):
    return date(month.year - 1, 12, 1) if month.month == 1 else date(month.year, month.month - 1, 1)


def month_end(month):
    """The last day of `month`."""
    return date.fromordinal(month_range(month).toordinal() - 1)


# --- Which pot a category spends from ---------------------------------------


def is_income(category):
    """An Income category, or a subcategory of one: no pot, its money goes
    to To assign."""
    parent = category.parent if category.parent_id else None
    return category.budget_kind == Kind.INCOME or (parent is not None and parent.budget_kind == Kind.INCOME)


def is_covered(category):
    """A subcategory without a rule of its own under a parent that covers
    its subcategories. A loan's payment category keeps its own pot: its
    loans set its rule."""
    parent = category.parent if category.parent_id else None
    return parent is not None and parent.covers_subcategories and category.budget_kind == Kind.MANUAL


def has_pot(category):
    """Whether `category` is a pot of its own (tabs aren't budgeted at all)."""
    return not is_income(category) and not is_covered(category)


def pot_of(categories):
    """{category id: id of the pot it spends from, or None for To assign}:
    a covered subcategory its parent's, an Income category none, every
    other category its own - see "Which pot a category spends from"."""
    by_id = {c.id: c for c in categories}
    mapping = {}
    for category in categories:
        parent = by_id.get(category.parent_id)
        if category.budget_kind == Kind.INCOME or (parent is not None and parent.budget_kind == Kind.INCOME):
            mapping[category.id] = None
        elif parent is not None and parent.covers_subcategories and category.budget_kind == Kind.MANUAL:
            mapping[category.id] = parent.id
        else:
            mapping[category.id] = category.id
    return mapping


# --- Money --------------------------------------------------------------------


def budget_accounts():
    """Everyday and Savings accounts, archived ones included, never the
    off-bank account - see "Budget accounts"."""
    return Account.objects.filter(account_type__in=BUDGET_TYPES, is_off_bank=False)


def budget_money(at=None):
    """The budget money at the end of `at`, or with every row: the budget
    accounts' money plus what is on open tabs - see "Budget accounts"."""
    accounts = budget_accounts()
    starting = accounts.aggregate(total=Sum("starting_balance_cents"))["total"] or 0
    rows = Transaction.objects.ledger_rows().filter(account__in=accounts)
    if at is not None:
        rows = rows.filter(date__lte=at)
    return starting + (rows.aggregate(total=Sum("amount_cents"))["total"] or 0) + tab_money(at)


def tab_money(at=None):
    """The tabs' net balance at the end of `at`, or with every row: what
    people owe the household minus what it owes them. A tab is like a small
    account in the budget money, so lending to one, repaying one and what a
    tab's person paid for don't move To assign by themselves - see "Tabs
    count as budget money"."""
    rows = Transaction.objects.counted_rows().in_tabs()
    if at is not None:
        rows = rows.filter(date__lte=at)
    return -(rows.aggregate(total=Sum("amount_cents"))["total"] or 0)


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


# --- Free money -----------------------------------------------------------------


def money_split(start, mapping, reserve_ids, month=None):
    """The budget money split into earmarked, free and waiting, at the end of
    `month`, or today, where later fills already count as in To assign -
    see "Buffer money". Planned money is what the non-buffer pots hold above
    zero; free is the rest of the budget money minus what waits, so a pot
    below zero lowers it and a reserve's money counts as free. Also returns
    every pot's balance at that moment."""
    if month is None:
        balances = _subtract(fills_by_pot(start), outflow_by_pot(mapping, start))
        budget, waiting_cents = budget_money(), waiting(start)
    else:
        end = month_end(month)
        balances = balances_at(mapping, start, month)
        budget, waiting_cents = budget_money(end), waiting(start, end)
    earmarked = sum(max(0, cents) for pot, cents in balances.items() if pot not in reserve_ids)
    return {
        "budget_cents": budget,
        "earmarked_cents": earmarked,
        # What a pot below zero spent left the budget money without leaving
        # earmarked money, so it comes out of free money.
        "free_cents": budget - earmarked - waiting_cents,
        "waiting_cents": waiting_cents,
        "balances": balances,
    }


def _monthly(rows, key=None):
    """{month: total}, or {(key, month): total}, of `rows` summed per
    calendar month of their date."""
    fields = ["month"] if key is None else [key, "month"]
    grouped = rows.annotate(month=TruncMonth("date")).values(*fields).annotate(total=Sum("amount_cents"))
    if key is None:
        return {r["month"]: r["total"] for r in grouped}
    return {(r[key], r["month"]): r["total"] for r in grouped}


def month_end_splits(start, mapping, reserve_ids, months):
    """{month: money_split at its end} for finished `months` on or after the
    start month, from one grouped query per source instead of a pass per
    month - the same figures as money_split(start, mapping, reserve_ids, m)."""
    months = sorted(months)
    if not months:
        return {}
    last = months[-1]
    last_end = month_end(last)
    accounts = budget_accounts()
    starting = accounts.aggregate(total=Sum("starting_balance_cents"))["total"] or 0
    ledger = _monthly(Transaction.objects.ledger_rows().filter(account__in=accounts, date__lte=last_end))
    tabs = _monthly(Transaction.objects.counted_rows().in_tabs().filter(date__lte=last_end))
    waiting_rows = _monthly(
        Transaction.objects.counted_rows()
        .excluding_adjustments()
        .filter(account__in=accounts, category__isnull=True, transfer_counterpart__isnull=True)
        .filter(date__gte=start, date__lte=last_end)
    )
    fills = {
        (r["category_id"], r["month"]): r["total"]
        for r in PotFill.objects.filter(month__gte=start, month__lte=last)
        .values("category_id", "month")
        .annotate(total=Sum("amount_cents"))
    }
    outflow = _monthly(
        Transaction.objects.counted_rows()
        .excluding_adjustments()
        .filter(category__isnull=False, date__gte=start, date__lte=last_end),
        key="category_id",
    )

    def upto(by_month, month):
        return sum(cents for m, cents in by_month.items() if m <= month)

    result = {}
    for month in months:
        balances = {}
        for (category_id, m), cents in fills.items():
            if m <= month:
                balances[category_id] = balances.get(category_id, 0) + cents
        for (category_id, m), cents in outflow.items():
            pot = mapping.get(category_id)
            if pot is not None and m <= month:
                # `cents` is the rows' sum, below zero for spending.
                balances[pot] = balances.get(pot, 0) + cents
        budget = starting + upto(ledger, month) - upto(tabs, month)
        waiting_cents = upto(waiting_rows, month)
        earmarked = sum(max(0, cents) for pot, cents in balances.items() if pot not in reserve_ids)
        result[month] = {
            "budget_cents": budget,
            "earmarked_cents": earmarked,
            "free_cents": budget - earmarked - waiting_cents,
            "waiting_cents": waiting_cents,
            "balances": balances,
        }
    return result


def reserves_of(categories, mapping):
    """The reserve pots among `categories`."""
    return [c for c in categories if c.is_reserve and mapping.get(c.id) == c.id]


# --- Rules --------------------------------------------------------------------


def has_condition(pot):
    return pot.condition_reserve_id is not None and pot.condition_percent is not None


def reserves_below(categories, pots, balances, month):
    """{buffer id: how far it is below its goal, 0 at or above it} for the
    buffers the conditions of `pots` look at, with `balances` the pot
    balances at the end of `month` (or today) and the goal `month` has - see
    "A condition is checked at the month before"."""
    ids = {p.condition_reserve_id for p in pots if has_condition(p)}
    reserves = [c for c in categories if c.id in ids and c.is_reserve]
    figures = reserve_figures(reserves, balances, month) if reserves else {}
    return {rid: f["below_cents"] for rid, f in figures.items()}


def rules_for(pots, month, start, loan_lines=None, below=None):
    """{pot id: Rule} for `month`. A yearly amount in the start month's
    year is the share from the start month through December. `below` is
    {buffer id: how far below its goal}: a pot whose condition's buffer is below
    fills its percentage of the month's amount."""
    below = below or {}
    amounts, own = monthly_limits(month, loan_lines)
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
                    kind, amount_cents=amount, due_month=row.due_month, due_day=row.due_day,
                    full_year_cents=row.amount_cents if amount != row.amount_cents else None,
                )
        elif kind in (Kind.MANUAL, Kind.INCOME):
            rules[pot.id] = Rule(kind)
        else:
            amount = amounts.get(pot.id)
            holds = has_condition(pot) and bool(below.get(pot.condition_reserve_id)) and amount is not None
            rules[pot.id] = Rule(
                kind,
                amount_cents=reduced(amount, pot.condition_percent) if holds else amount,
                cap_cents=caps.get(pot.id),
                own_month=pot.id in own,
                reduced_percent=pot.condition_percent if holds else None,
                reserve_id=pot.condition_reserve_id if holds else None,
                full_cents=amount if holds else None,
                reserve_below_cents=int(below[pot.condition_reserve_id]) if holds else None,
            )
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
    filled_before_in_year_cents: int = 0
    spenders: list = field(default_factory=list)

    @property
    def below_proposal(self):
        return self.proposal_cents is not None and self.filled_cents < self.proposal_cents


def pot_months(month, start, loan_lines=None, below=None):
    """{pot id: PotMonth} for `month` (on or after the start month). A
    condition holds when its reserve was below its goal at the end of the
    month before, unless `below` says otherwise (the forecast's guess)."""
    categories = list(budgeted_categories().select_related("parent"))
    mapping = pot_of(categories)
    pots = [c for c in categories if mapping[c.id] == c.id]
    before = previous_month(month)
    carry = balances_at(mapping, start, before)
    if below is None:
        # In the start month that is the day before it, when pots hold nothing.
        below = reserves_below(categories, pots, carry, before)
    rules = rules_for(pots, month, start, loan_lines, below)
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
            proposal_cents=proposal(rules[pot.id], month, carry_cents, filled_in_year.get(pot.id, 0), spent_cents),
            filled_before_in_year_cents=filled_in_year.get(pot.id, 0),
            spenders=[c.id for c in categories if mapping[c.id] == pot.id and c.id != pot.id],
        )
    return result



def buffers_holding(pot_list):
    """Needs attention's buffers that make pots fill less this month: each
    with how far it was below its goal at the end of last month and its pots
    with their percentage, by name - see openspec/specs/overview, "A buffer
    making pots fill less needs attention"."""
    by_buffer = {}
    for p in pot_list:
        if p.rule.reduced_percent is None:
            continue
        item = by_buffer.setdefault(
            p.rule.reserve_id,
            {"category_id": p.rule.reserve_id, "below_cents": p.rule.reserve_below_cents, "pots": []},
        )
        item["pots"].append({"category_id": p.category.id, "category_name": p.category.name, "percent": p.rule.reduced_percent})
    names = {p.category.id: p.category.name for p in pot_list}
    items = []
    for item in by_buffer.values():
        item["category_name"] = names.get(item["category_id"], "")
        item["pots"].sort(key=lambda p: p["category_name"].lower())
        items.append(item)
    return sorted(items, key=lambda i: i["category_name"].lower())


# --- The shortfall ------------------------------------------------------------

# A By date pot this many days or fewer before its due date is listed when
# it doesn't hold its amount yet - see openspec/specs/overview.
DUE_WITHIN_DAYS = 30


def shortfall(to_assign_cents, balances):
    """How much To assign and every pot are below zero together."""
    return max(0, -to_assign_cents) + sum(max(0, -cents) for cents in balances)


def shortfall_at(start, month, mapping):
    """The shortfall at the end of `month`, from fills through that month."""
    return shortfall(to_assign_at(start, month, mapping), balances_at(mapping, start, month).values())


def lasting_shortfall(start, today, today_cents, mapping):
    """Needs attention's shortfall item, or None: a shortfall at the end of
    each of the last two finished months, with today's amount, or the last
    month-end's when there is none today - see "A lasting shortfall needs
    attention"."""
    last = previous_month(today.replace(day=1))
    before = previous_month(last)
    if before < start:
        return None
    at_last = shortfall_at(start, last, mapping)
    if at_last <= 0 or shortfall_at(start, before, mapping) <= 0:
        return None
    return {"amount_cents": today_cents or at_last, "months": 2}


# Free money falling at this many month ends in a row needs attention - see
# openspec/specs/overview, "Buffer money falling needs attention".
FALLING_MONTHS = 3


def free_money_falling(start, today, mapping, reserve_ids):
    """Needs attention's buffer money item, or None: buffer money lower at the
    end of each of the last FALLING_MONTHS finished months than at the month
    end before, with the fall over those months. It needs one more month end
    from the start month on to compare the first with."""
    months = [previous_month(today.replace(day=1))]
    for _ in range(FALLING_MONTHS):
        months.insert(0, previous_month(months[0]))
    if months[0] < start:
        return None
    splits = month_end_splits(start, mapping, reserve_ids, months)
    free = [splits[m]["free_cents"] for m in months]
    if any(later >= earlier for earlier, later in zip(free, free[1:])):
        return None
    return {"amount_cents": free[0] - free[-1], "months": FALLING_MONTHS}


def next_due(rule, today):
    """A By date pot's next due date on or after today."""
    this_year = due_date(date(today.year, rule.due_month or 12, 1), rule.due_day or 1)
    return this_year if this_year >= today else due_date(date(today.year + 1, rule.due_month or 12, 1), rule.due_day or 1)


# --- One month, as the Budgets page shows it -------------------------------


def _verdict(pots, month, today, ended_short_cents):
    if month < today.replace(day=1):
        return {"kind": "ended", "short_cents": ended_short_cents}
    return {
        "kind": "open",
        "to_fill": sum(1 for p in pots if p.below_proposal),
        "below_zero": sum(1 for p in pots if p.available_cents < 0),
    }


def envelope_month(month, today, settings=None):
    """Everything the Budgets page, the overview and the MCP tool show for a
    month - see the design's decision 6. Callers bring loan matches up to
    date first (sync_loans). Without a start month, or before it, the
    result says so and has no pots."""
    settings = settings or BudgetSettings.load()
    start = settings.start_month
    base = {"month": month, "start_month": start}
    if start is None or month < start:
        return {**base, "started": False}

    categories = list(budgeted_categories().select_related("parent").prefetch_related("bills"))
    by_id = {c.id: c for c in categories}
    mapping = pot_of(categories)
    loans = month_loan_lines(month, today)
    pots = pot_months(month, start, loans)
    current_or_later = month >= today.replace(day=1)
    if not current_or_later:
        for pot in pots.values():
            pot.proposal_cents = None
    bills = bill_rows(
        [c for c in categories if c.budget_kind == Kind.BILLS], subcategories_by_parent(categories), month, today, loans
    )
    outflow = outflow_by_category(month, month_range(month))
    # A buffer's balance at the end of the viewed month against that month's
    # goal - see "A buffer below its goal".
    reserves = reserves_of(categories, mapping)
    reserve_rows = reserve_figures(reserves, {pot_id: p.available_cents for pot_id, p in pots.items()}, month)

    # A top-level pot with subcategory pots under it groups them.
    grouping = {c.parent_id for c in categories if c.parent_id is not None and mapping[c.id] == c.id}
    rows = []
    for pot in sorted(pots.values(), key=lambda p: p.category.name.lower()):
        category = pot.category
        row = {
            "category_id": category.id,
            "category_name": category.name,
            "parent_id": category.parent_id,
            "kind": category.budget_kind,
            "covers_subcategories": category.covers_subcategories,
            "groups": category.id in grouping,
            "rule": {
                # The rule's own amount: the editor shows and saves it, so a
                # condition that holds never becomes the rule's amount.
                "amount_cents": pot.rule.full_cents if pot.rule.reduced_percent is not None else pot.rule.amount_cents,
                "cap_cents": pot.rule.cap_cents,
                "due_month": pot.rule.due_month,
                "due_day": pot.rule.due_day,
                "payments_cents": pot.rule.payments_cents,
                "full_year_cents": pot.rule.full_year_cents,
                "own_month": pot.rule.own_month,
                "condition": (
                    {
                        "reserve_id": category.condition_reserve_id,
                        "reserve_name": by_id[category.condition_reserve_id].name,
                        "percent": category.condition_percent,
                        "holds": pot.rule.reduced_percent is not None,
                        # The reduced amount this month, while it holds.
                        "amount_cents": pot.rule.amount_cents if pot.rule.reduced_percent is not None else None,
                    }
                    if has_condition(category) and category.condition_reserve_id in by_id
                    else None
                ),
            },
            "filled_cents": pot.filled_cents,
            "spent_cents": pot.spent_cents,
            "carry_cents": pot.carry_cents,
            "available_cents": pot.available_cents,
            "proposal_cents": pot.proposal_cents,
            "below_proposal": pot.below_proposal,
            # Yearly and By date pots: what was filled of the year's amount.
            "filled_this_year_cents": (
                pot.filled_before_in_year_cents + pot.filled_cents
                if category.budget_kind in (Kind.YEARLY, Kind.TARGET) else None
            ),
            "loan": category.id in loans,
            "reserve": reserve_rows.get(category.id),
            "counts_as_saving": category.counts_as_saving,
            "spenders": [
                {"category_id": cid, "category_name": by_id[cid].name, "spent_cents": outflow.get(cid, 0)}
                for cid in sorted(pot.spenders, key=lambda cid: by_id[cid].name.lower())
            ],
        }
        if category.budget_kind == Kind.BILLS:
            figures = bills.get(category.id) or {}
            row.update(
                bills=figures.get("bills", []),
                extras=figures.get("extras", []),
                review=figures.get("review", False),
                paid_count=figures.get("paid_count", 0),
                unpaid_cents=figures.get("unpaid_cents", 0),
            )
        rows.append(row)

    # Income categories: what each brought into To assign this month.
    income = [
        {
            "category_id": c.id,
            "category_name": c.name,
            "parent_id": c.parent_id,
            "in_cents": -outflow.get(c.id, 0),
        }
        for c in sorted(categories, key=lambda c: c.name.lower())
        if mapping[c.id] is None
    ]

    to_assign_cents = to_assign(start, mapping)
    waiting_cents = waiting(start)
    free = money_split(start, mapping, {r.id for r in reserves})
    short_today = shortfall(to_assign_cents, balances_at(mapping, start, today.replace(day=1)).values())
    ended_short = 0 if current_or_later else shortfall_at(start, month, mapping)
    pot_list = list(pots.values())

    below_zero = sorted(
        (
            {"category_id": p.category.id, "category_name": p.category.name, "below_cents": -p.available_cents}
            for p in pot_list
            if p.available_cents < 0
        ),
        key=lambda i: (-i["below_cents"], i["category_name"].lower()),
    )
    by_date = []
    if month == today.replace(day=1):
        for p in pot_list:
            if p.category.budget_kind != Kind.TARGET or p.rule.amount_cents is None or p.available_cents < 0:
                continue
            due = next_due(p.rule, today)
            days = (due - today).days
            if days <= DUE_WITHIN_DAYS and p.available_cents < p.rule.amount_cents:
                by_date.append(
                    {
                        "category_id": p.category.id,
                        "category_name": p.category.name,
                        "short_cents": p.rule.amount_cents - p.available_cents,
                        "due_date": due,
                        "days": days,
                    }
                )
        by_date.sort(key=lambda i: (i["due_date"], i["category_name"].lower()))

    # Missed bills read their parent's name from the rows, which may be an
    # Income category.
    bill_attention_rows = rows + [{**c, "kind": Kind.INCOME} for c in income]

    return {
        **base,
        "started": True,
        "current": month == today.replace(day=1),
        "pots": rows,
        "income": income,
        "headline": {
            "to_assign_cents": to_assign_cents,
            "shortfall_cents": short_today,
            "waiting_cents": waiting_cents,
            "tabs_cents": tab_money(),
            "free_cents": free["free_cents"],
            "earmarked_cents": free["earmarked_cents"],
            "filled_cents": sum(p.filled_cents for p in pot_list),
            "spent_cents": sum(p.spent_cents for p in pot_list),
            "fill_all_cents": sum(p.proposal_cents - p.filled_cents for p in pot_list if p.below_proposal),
            "verdict": _verdict(pot_list, month, today, ended_short),
        },
        "attention": {
            "shortfall": lasting_shortfall(start, today, short_today, mapping),
            "free_falling": free_money_falling(start, today, mapping, {r.id for r in reserves}),
            "below_zero": below_zero,
            "by_date": by_date,
            "buffers_holding": buffers_holding(pot_list),
            "bills": attention_bills(bill_attention_rows),
        },
    }
