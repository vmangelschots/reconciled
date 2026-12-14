"""The Everyday forecast: the pot's balance day by day over 30 or 90 days,
from bills, loan installments, budgets and expected items - see
openspec/specs/forecasting.

Nothing is stored. Every item comes from the code that owns its rules
(bill states from budgets/bills.py, installment states from
transactions/loans.py, pots from budgets/envelopes.py, expected items from forecasting/expected.py), so the
forecast never disagrees with the Budgets page or a loan's schedule.

The current month knows what already happened: what is paid, posted or
received is left out, and what is late is expected tomorrow. Later months
take every item on its day.
"""

from datetime import date, timedelta

from accounts.models import Loan
from budgets.bills import bill_rows, due_date
from budgets.envelopes import has_condition, outflow_by_pot, pot_months, pot_of, reserves_below
from budgets.loan_bills import loan_lines as month_loan_lines
from budgets.loan_categories import loan_categories
from budgets.models import BudgetSettings, Category
from budgets.rules import reduced
from budgets.summary import budgeted_categories, monthly_limits, subcategories_by_parent
from budgets.utils import month_range
from budgets.yearly import budgeted_period, prorated_cents, target_counts, values_for_year
from reports.balances import net_worth_at, tier_balance
from transactions.loans import DUE, MISSED, UPCOMING, installment_states

from .expected import blocked_category_ids, month_status, pot_tier
from .models import ExpectedItem

HORIZONS = (30, 90)
NET_WORTH_YEARS = (1, 3, 5)

# Bill states still to be paid, and so forecast.
OPEN_BILL_STATES = {"upcoming", "due_soon", "not_seen"}
YEARLY_KINDS = {Category.BudgetKind.YEARLY, Category.BudgetKind.TARGET}


def _months(first, last):
    """First-of-month dates from `first`'s month through `last`'s."""
    month = first.replace(day=1)
    while month <= last:
        yield month
        month = month_range(month)


def _item(day, cents, name, source, detail, link, late_since=None):
    return {
        "date": day,
        "amount_cents": cents,
        "name": name,
        "source": source,
        "detail": detail,
        "late_since": late_since,
        "link": link,
    }


def _when(day, today):
    """(date it is forecast on, original day when moved): a day of today or
    earlier is expected tomorrow."""
    return (day, None) if day > today else (today + timedelta(days=1), day)


class _Budgets:
    """Budget figures shared by the collectors, loaded once: this month's
    bill lines and, once envelopes have started, each pot's Available."""

    def __init__(self, today):
        self.today = today
        self.categories = list(budgeted_categories().select_related("parent").prefetch_related("bills", "yearly_budgets"))
        self.by_id = {c.id: c for c in self.categories}
        self.loan_ids = loan_categories()
        self.this_month = today.replace(day=1)
        self.start = BudgetSettings.load().start_month
        self.mapping = pot_of(self.categories)
        loans = month_loan_lines(self.this_month, today)
        self.rows_by_id = bill_rows(
            [c for c in self.categories if c.budget_kind == Category.BudgetKind.BILLS],
            subcategories_by_parent(self.categories),
            self.this_month,
            today,
            loans,
        )
        started = self.start is not None and self.this_month >= self.start
        self.pots = pot_months(self.this_month, self.start, loans) if started else None
        # Whether each conditioned pot's reserve is below its goal today: the
        # best guess for later months - see "A reduced pot in the forecast".
        self.below_today = (
            reserves_below(
                self.categories,
                [p.category for p in self.pots.values()],
                {pid: p.available_cents for pid, p in self.pots.items()},
                self.this_month,
            )
            if started
            else {}
        )
        self.spent_this_month = outflow_by_pot(self.mapping, self.this_month, month_range(self.this_month))

    def bills_category(self, category):
        return category.budget_kind == Category.BudgetKind.BILLS and category.id not in self.loan_ids

    def bills_counting(self, category, month):
        return [b for b in category.bills.all() if b.counts_in(month)]

    def later_month_amount(self, category, amount_cents):
        """A later month's amount, reduced while the pot's condition holds
        today."""
        if has_condition(category) and self.below_today.get(category.condition_reserve_id):
            return reduced(amount_cents, category.condition_percent)
        return amount_cents

    def left_this_month(self, category, amount_cents):
        """What a pot still takes this month: its Available today, or before
        envelopes start, its amount minus the month's spending."""
        if self.pots is not None:
            return max(self.pots[category.id].available_cents, 0)
        return max((amount_cents or 0) - self.spent_this_month.get(category.id, 0), 0)


def _bill_items(budgets, today, end):
    items, missed = [], []
    for category in budgets.categories:
        if not budgets.bills_category(category):
            continue
        link = {"category": category.id}
        for month in _months(today, end):
            if month == budgets.this_month:
                row = budgets.rows_by_id.get(category.id) or {}
                for line in row.get("bills", []):
                    if line["state"] == "missed":
                        missed.append(_item(line["due_date"], -line["amount_cents"], line["name"], "bill",
                                            {"category": category.name}, {**link, "month": month}))
                    if line["state"] not in OPEN_BILL_STATES:
                        continue
                    day, late_since = _when(line["due_date"], today)
                    items.append(_item(day, -line["amount_cents"], line["name"], "bill",
                                       {"category": category.name}, {**link, "month": month}, late_since))
            else:
                for bill in budgets.bills_counting(category, month):
                    items.append(_item(due_date(month, bill.day), -bill.amount_cents, bill.name, "bill",
                                       {"category": category.name}, {**link, "month": month}))
    return items, missed


def _installment_items(today, end, tier, interest=False):
    """Installments of loans paid from `tier` (every active loan when None),
    each taking its payment - or only its interest with `interest`, as net
    worth sees it: the principal lowers the debt by as much as it leaves."""
    items, missed = [], []
    this_month = today.replace(day=1)
    loans = Loan.objects.filter(account__archived=False).select_related("account", "paid_from").prefetch_related(
        "corrections", "adjustments"
    )
    for loan in loans:
        if tier is not None and loan.paid_from.tier != tier:
            continue
        for installment, state, _ in installment_states(loan, today):
            if installment.date > end:
                break
            cents = -(installment.interest_cents if interest else installment.payment_cents)
            link = {"account": loan.account_id, "installment": installment.number}
            detail = {"loan": loan.account.name, "number": installment.number, "of": loan.term_months}
            if state == MISSED and installment.date >= this_month:
                missed.append(_item(installment.date, cents, loan.account.name, "installment", detail, link))
            if state not in (DUE, UPCOMING) or installment.date < this_month:
                continue
            day, late_since = _when(installment.date, today)
            items.append(_item(day, cents, loan.account.name, "installment", detail, link, late_since))
    return items, missed


def _spread(total_cents, first, last):
    """{day: cents} spreading `total_cents` evenly over first..last, the
    remainder on the last day so the total is exact."""
    days = (last - first).days + 1
    if total_cents <= 0 or days <= 0:
        return {}
    each, rest = divmod(total_cents, days)
    spread = {first + timedelta(days=i): each for i in range(days)}
    spread[last] += rest
    return spread


def _budget_item(name, category_id, month, spread, end, total_cents, until, kind):
    """One line for a spread budget: the part within the horizon, and its
    daily amounts."""
    within = {day: cents for day, cents in spread.items() if day <= end}
    if not within:
        return None
    first = min(within)
    item = _item(first, -sum(within.values()), name, "budget",
                 {"kind": kind, "total_cents": total_cents, "until": until},
                 {"category": category_id, "month": month})
    item["per_day"] = {day: -cents for day, cents in within.items()}
    return item


SPREAD_KINDS = {Category.BudgetKind.TOP_UP, Category.BudgetKind.ADD_MONTHLY}


def _monthly_budget_items(budgets, today, end):
    """Top up to and Add each month pots: this month what is left of them
    over the days after today, later months their amount over the month.
    Save up to and Manual pots aren't spread - see openspec/specs/forecasting."""
    items = []
    tomorrow = today + timedelta(days=1)
    for month in _months(tomorrow, end):
        last = month_range(month) - timedelta(days=1)
        amounts, _ = monthly_limits(month, loan_lines={})
        for category in budgets.categories:
            if category.budget_kind not in SPREAD_KINDS:
                continue
            if month == budgets.this_month:
                if budgets.pots is None and category.id not in amounts:
                    continue
                total, first = budgets.left_this_month(category, amounts.get(category.id)), tomorrow
            elif category.id in amounts:
                total, first = max(budgets.later_month_amount(category, amounts[category.id]), 0), month
            else:
                continue
            item = _budget_item(category.name, category.id, month, _spread(total, first, last), end, total, last,
                                "monthly")
            if item:
                items.append(item)
    return items


def _due_dates(values, after, end):
    """A By date pot's due dates in (after, end]."""
    year = after.year
    while True:
        due = due_date(date(year, values.due_month, 1), values.due_day)
        if due > end:
            return
        if due > after:
            yield due
        year += 1


def _yearly_items(budgets, today, end):
    """Yearly pots spread what is left of the year's amount over the rest of
    the year, and later years' amounts over those years; By date pots are an
    outflow on each due date, the first less what was spent since the due
    date before it."""
    items = []
    tomorrow = today + timedelta(days=1)
    start = budgets.start
    for category in budgets.categories:
        kind = category.budget_kind
        if kind not in YEARLY_KINDS:
            continue
        rows = category.yearly_budgets.all()
        if not rows:
            continue
        if kind == Category.BudgetKind.TARGET:
            first = True
            for due in _due_dates(values_for_year(rows, today.year), today, end):
                values = values_for_year(rows, due.year)
                if values is None or not target_counts(due, start):
                    continue
                left = values.amount_cents
                if first:
                    previous = due_date(date(due.year - 1, values.due_month, 1), values.due_day)
                    spent = outflow_by_pot(budgets.mapping, previous + timedelta(days=1))
                    left -= spent.get(category.id, 0)
                first = False
                if left > 0:
                    items.append(_item(due, -left, category.name, "target", {"due": due},
                                       {"category": category.id, "month": due.replace(day=1)}))
            continue
        for year in range(today.year, end.year + 1):
            period = budgeted_period(year, start)
            values = values_for_year(rows, year)
            if period is None or values is None:
                continue
            total = prorated_cents(values.amount_cents, year, start)
            first = period[0]
            if year == today.year:
                spent = outflow_by_pot(budgets.mapping, max(period[0], date(year, 1, 1)), date(year + 1, 1, 1))
                total = max(total - spent.get(category.id, 0), 0)
                first = max(first, tomorrow)
            item = _budget_item(category.name, category.id, first.replace(day=1), _spread(total, first, period[1]),
                                end, total, period[1], "yearly")
            if item:
                items.append(item)
    return items


def _expected_items(today, end, tier, transfers=True):
    """Expected items on their days. Without `transfers`, items recognised
    by an account are left out: for net worth they move money between the
    user's own accounts."""
    items = []
    blocked = blocked_category_ids()
    this_month = today.replace(day=1)
    for item in ExpectedItem.objects.select_related("category", "account"):
        if not transfers and item.account_id is not None:
            continue
        status = month_status(item, today, blocked=blocked, tier=tier)
        if status.next_on is None:
            continue
        detail = {"category": item.category.name if item.category else None,
                  "account": item.account.name if item.account else None}
        link = {"expected": item.id}
        late_since = None
        if status.status in ("late", "unrecognisable") and status.next_on == today + timedelta(days=1):
            late_since = due_date(this_month, item.day)
            late_since = late_since if late_since <= today else None
        first = status.next_on
        if first <= end:
            items.append(_item(first, item.signed_cents, item.name, "expected", detail, link, late_since))
        month = month_range(first.replace(day=1))
        while due_date(month, item.day) <= end:
            items.append(_item(due_date(month, item.day), item.signed_cents, item.name, "expected", detail, link))
            month = month_range(month)
    return items


def everyday_forecast(today, horizon_days):
    """The pot's forecast from the end of `today` over `horizon_days`:
    {tier, start_balance_cents, horizon_days, items, missed, points,
    lowest, has_income}. Points run from today (the start balance) to the
    horizon's last day; `lowest` is the lowest point after today."""
    end = today + timedelta(days=horizon_days)
    tier = pot_tier()
    start_balance = tier_balance(tier, today)
    budgets = _Budgets(today)

    bills, missed_bills = _bill_items(budgets, today, end)
    installments, missed_installments = _installment_items(today, end, tier)
    items = [
        *bills,
        *installments,
        *_monthly_budget_items(budgets, today, end),
        *_yearly_items(budgets, today, end),
        *_expected_items(today, end, tier),
    ]
    items = [i for i in items if today < i["date"] <= end]

    by_day = {}
    for item in items:
        for day, cents in (item.get("per_day") or {item["date"]: item["amount_cents"]}).items():
            by_day[day] = by_day.get(day, 0) + cents

    points, balance = [], start_balance
    for offset in range(horizon_days + 1):
        day = today + timedelta(days=offset)
        balance += by_day.get(day, 0)
        points.append({"date": day, "balance_cents": balance})
    lowest = min(points[1:], key=lambda p: p["balance_cents"]) if len(points) > 1 else None

    for item in items:
        item.pop("per_day", None)
    order = {"expected": 0, "bill": 1, "installment": 2, "target": 3, "budget": 4}
    items.sort(key=lambda i: (i["date"], order[i["source"]], i["name"]))
    missed = sorted(missed_bills + missed_installments, key=lambda i: (i["date"], i["name"]))
    return {
        "tier": tier,
        "start_balance_cents": start_balance,
        "horizon_days": horizon_days,
        "items": items,
        "missed": missed,
        "points": points,
        "lowest": lowest,
        "has_income": ExpectedItem.objects.filter(direction=ExpectedItem.Direction.IN).exists(),
    }


def _month_end(month):
    return month_range(month) - timedelta(days=1)


def net_worth_forecast(today, months):
    """Net worth from today to the end of the month `months` months after
    this one, as {start_cents, months: [{month, total_cents,
    change_cents}], has_income, empty}: this month at today, then one row
    per month end. Built from the Everyday forecast's items, counted the net
    worth way: a loan installment is its interest, for every active loan,
    and an item recognised by an account is a transfer between the user's
    own accounts. Investments and property keep today's value. See
    openspec/specs/forecasting."""
    this_month = today.replace(day=1)
    last_month = this_month
    for _ in range(months):
        last_month = month_range(last_month)
    end = _month_end(last_month)
    start = net_worth_at(today)
    budgets = _Budgets(today)

    bills, _ = _bill_items(budgets, today, end)
    installments, _ = _installment_items(today, end, None, interest=True)
    items = [
        *bills,
        *installments,
        *_monthly_budget_items(budgets, today, end),
        *_yearly_items(budgets, today, end),
        *_expected_items(today, end, None, transfers=False),
    ]
    items = [i for i in items if today < i["date"] <= end]

    # The current month reports today, as net worth history does, so the
    # rest of this month counts towards the next month's change.
    first_ahead = month_range(this_month)
    by_month = {}
    for item in items:
        for day, cents in (item.get("per_day") or {item["date"]: item["amount_cents"]}).items():
            key = max(day.replace(day=1), first_ahead)
            by_month[key] = by_month.get(key, 0) + cents

    rows = [{"month": this_month.strftime("%Y-%m"), "total_cents": start, "change_cents": 0}]
    total, month = start, first_ahead
    while month <= last_month:
        change = by_month.get(month, 0)
        total += change
        rows.append({"month": month.strftime("%Y-%m"), "total_cents": total, "change_cents": change})
        month = month_range(month)
    return {
        "start_cents": start,
        "months": rows,
        "has_income": ExpectedItem.objects.filter(direction=ExpectedItem.Direction.IN).exists(),
        "empty": not items,
    }
