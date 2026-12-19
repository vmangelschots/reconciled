"""A demo household for the public demo environment and for looking at the app
by hand. Dates follow the day it runs, so Overview, Budgets and Forecast always
have something current.

The household is fictional: the Janssens-De Smet family, two working parents
and two children in a terraced house with a mortgage. About four months of
history run up to today. Only national chains and services appear by name;
people, employers and amounts are made up. See openspec/specs/demo-environment.

On the demo environment the backend's init container runs `seed_demo --if-empty`
and a nightly job runs `seed_demo --reset`.
"""

import calendar
import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Account
from backup.format import clear_household
from budgets.fills import fill_all, set_fill
from budgets.models import Bill, BudgetSettings, Category, CategoryLimit, YearlyBudget
from forecasting.models import ExpectedItem
from households.context import household_context
from households.models import Household, Membership
from transactions import loans, splits, transfers
from transactions.models import Transaction

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo-pass-123"
DEMO_HOUSEHOLD_NAME = "Demo"

# Months of history before the current one. Envelopes start one month later,
# so the oldest month holds what was paid before budgeting began.
HISTORY_MONTHS = 4
ENVELOPE_MONTHS = 3
# Fixed, so a reset on the same day gives the same household.
RANDOM_SEED = "reconciled-demo"


class Command(BaseCommand):
    help = (
        "Create a demo household with accounts, transactions, bills, budgets and a loan. "
        "Safe to run on every start; --reset replaces everything first."
    )

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument(
            "--if-empty",
            action="store_true",
            help="Seed only when the installation has no households at all",
        )
        group.add_argument(
            "--reset",
            action="store_true",
            help="Delete every household and the demo login, then seed again",
        )

    def handle(self, *args, **options):
        User = get_user_model()
        with transaction.atomic():
            if options["reset"]:
                self._wipe()
            elif options["if_empty"]:
                if Household.objects.exists():
                    self.stdout.write("There are households already; nothing to do.")
                    return
            elif User.objects.filter(username=DEMO_USERNAME).exists():
                self.stdout.write("The demo household exists already; nothing to do.")
                return
            self._seed()

        self.stdout.write(
            self.style.SUCCESS(f"Demo household ready. Log in as {DEMO_USERNAME} / {DEMO_PASSWORD}")
        )

    def _wipe(self):
        """Remove every household, the demo login included, so the next seed is
        the only content. There is no sign-up on a demo instance, so anything
        here was entered through the demo login."""
        User = get_user_model()
        for household in Household.objects.all():
            with household_context(household):
                clear_household(household, keep_credentials=False)
            household.invites.all().delete()
            household.memberships.all().delete()
            household.delete()
        User.objects.filter(username=DEMO_USERNAME).delete()

    def _seed(self):
        User = get_user_model()
        household = Household.objects.create(name=DEMO_HOUSEHOLD_NAME)
        user = User.objects.create_user(username=DEMO_USERNAME, password=DEMO_PASSWORD)
        Membership.objects.create(user=user, household=household)
        with household_context(household):
            _seed_rows(date.today())

    # seed_demo is for demo data only; nothing here is meant to be private.


# --- The household, as data -------------------------------------------------

# key: (name, type, starting balance in cents)
ACCOUNTS = {
    "joint": ("Gezamenlijke rekening", "checking", 185000),
    "daily": ("Dagelijkse rekening", "checking", 100000),
    "savings": ("Spaarrekening", "savings", 650000),
    "visa": ("Visa", "credit_card", 0),
    "pension": ("Pensioensparen", "investment", 620000),
    "house": ("Woning", "property", 34500000),
    "mortgage": ("Hypotheek", "loan", 0),
}

# key: (name, parent key, kind, extra fields). Parents come before their
# subcategories. Rules and amounts are set in RULES below.
CATEGORIES = {
    "income": ("Income", None, "income", {}),
    "salary": ("Salary", "income", "income", {}),
    "child_benefit": ("Child benefit", "income", "income", {}),
    "food": ("Food", None, "manual", {}),
    "groceries": ("Groceries", "food", "top_up", {}),
    "takeaway": ("Takeaway", "food", "top_up", {}),
    "restaurant": ("Restaurant", "food", "yearly", {}),
    "home_household": ("Home & household", None, "manual", {}),
    "energy": ("Energy", "home_household", "bills", {}),
    "water": ("Water", "home_household", "yearly", {}),
    "internet": ("Internet & mobile", "home_household", "bills", {}),
    "household_goods": ("Household goods", "home_household", "manual", {}),
    "cat": ("Cat", "home_household", "yearly", {}),
    "housing": ("Housing", None, "manual", {}),
    "mortgage": ("Mortgage", "housing", "bills", {}),
    "property_tax": ("Property tax", "housing", "target", {}),
    "bank_fees": ("Bank fees", "housing", "bills", {}),
    "insurance": ("Insurance", None, "manual", {}),
    "home_insurance": ("Home insurance", "insurance", "bills", {}),
    "hospital_insurance": ("Hospitalisation insurance", "insurance", "bills", {}),
    "car_insurance": ("Car insurance", "insurance", "target", {}),
    # A parent with a rule is one pot covering its subcategories.
    "healthcare": ("Healthcare", None, "top_up", {"covers_subcategories": True}),
    "doctor": ("Doctor", "healthcare", "manual", {}),
    "pharmacy": ("Pharmacy", "healthcare", "manual", {}),
    "dentist": ("Dentist", "healthcare", "manual", {}),
    "transport": ("Transport", None, "manual", {}),
    "fuel": ("Fuel & charging", "transport", "manual", {}),
    "car_maintenance": ("Car maintenance", "transport", "add_monthly", {}),
    "public_transport": ("Public transport", "transport", "manual", {}),
    "kids": ("Kids", None, "manual", {}),
    "school": ("School costs", "kids", "top_up", {}),
    "pocket_money": ("Pocket money", "kids", "top_up", {}),
    "sports_club": ("Sports club", "kids", "yearly", {}),
    "clothing": ("Clothing", None, "yearly", {"covers_subcategories": True}),
    "clothing_kids": ("Clothing kids", "clothing", "manual", {}),
    "clothing_adults": ("Clothing adults", "clothing", "manual", {}),
    "leisure": ("Leisure", None, "manual", {}),
    "streaming": ("Streaming", "leisure", "bills", {}),
    "hobbies": ("Hobbies", "leisure", "manual", {}),
    "holidays": ("Holidays", "leisure", "yearly", {}),
    "savings": ("Savings", None, "manual", {}),
    # The household's emergency money: a buffer saving up to its goal, the
    # rule's maximum - see openspec/specs/envelopes, "Buffer pots".
    "emergency": ("Emergency budget", "savings", "save_up", {"is_reserve": True}),
    # Pension counts as saving in Reports.
    "pension": ("Pension savings", "savings", "add_monthly", {"counts_as_saving": True}),
    # Spending money halves while the emergency budget is below its goal -
    # see openspec/specs/fill-rules, "A condition on a reserve".
    "spending": ("Spending money", "savings", "top_up", {"condition_reserve": "emergency", "condition_percent": 50}),
    "next_car": ("Next car", "savings", "save_up", {}),
    # Pots without a rule: Fill all covers what they spend - see
    # openspec/specs/fill-rules, "No rule".
    "gifts": ("Gifts", None, "manual", {}),
    # A parent without a rule groups its subcategories' pots.
    "home": ("Home", None, "manual", {}),
    "garden": ("Garden", "home", "manual", {}),
    "furniture": ("Furniture", "home", "manual", {}),
    "tabs": ("Tabs", None, "manual", {"is_tab_group": True}),
    "tab_neighbours": ("Neighbours", "tabs", "manual", {}),
    "tab_work": ("Work expenses", "tabs", "manual", {}),
}

# Monthly amount (and cap) for Top up to, Add each month and Save up to.
LIMITS = {
    "groceries": (85000, None),
    "takeaway": (15000, None),
    "healthcare": (12000, None),
    "car_maintenance": (5000, None),
    "school": (6000, None),
    "pocket_money": (2000, None),
    "emergency": (40000, 800000),
    "pension": (8000, None),
    "spending": (30000, None),
    "next_car": (30000, 1200000),
}

# What the emergency budget already held when envelopes started: most of
# the savings, still below its goal, so Spending money is halved.
EMERGENCY_AT_START = 640000

# Yearly amounts. Yearly pots fill a twelfth a month, so spending since the
# start month stays below a third of the year to keep them above zero.
YEARLY = {
    "restaurant": 60000,
    "water": 48000,
    "cat": 36000,
    "sports_club": 45000,
    "clothing": 120000,
    "holidays": 250000,
}

# By date pots: (amount, months from now until due, day). Relative, so the
# due date is always ahead whatever month the seed runs in.
TARGETS = {
    "car_insurance": (68000, 2, 15),
    "property_tax": (114000, 5, 1),
}

# Bills: (category, name, day, cents). The late one gets today's day minus
# three, so it shows as late; see _seed_rows.
BILLS = (
    ("energy", "Engie", 18, 16800),
    ("internet", "Telenet", 12, 8400),
    ("internet", "Mobile Vikings", 5, 1500),
    ("bank_fees", "Account fees", 1, 250),
    ("home_insurance", "Ethias home", 6, 4680),
    ("hospital_insurance", "AG hospitalisation", 3, 3120),
    ("streaming", "Netflix", 8, 1349),
    ("streaming", "Spotify Family", 21, 1799),
    ("streaming", "Disney+", None, 999),
)


@dataclass(frozen=True)
class Recurring:
    """A payment that comes back every month on `day`, or on every
    `weekday` (0 is Monday) when that is set, optionally only every other
    week. `spread` is how far the amount may move either way, as a share
    of `cents`; 0 keeps it exact (bills must match their amount). Several
    payees take turns, picked at random."""

    payees: tuple
    category: str | None
    account: str
    cents: int
    day: int | None = None
    weekday: int | None = None
    every_other_week: bool = False
    spread: float = 0.0


RECURRING = (
    # Income on the joint account.
    Recurring(("Noordkade Logistics NV salaris",), "salary", "joint", 248000, day=25, spread=0.01),
    Recurring(("Atelier Verhulst BV loon",), "salary", "joint", 196000, day=28, spread=0.01),
    Recurring(("Groeipakket",), "child_benefit", "joint", 37240, day=9),
    # Bills, exact so they pay their bill.
    Recurring(("Engie Electrabel",), "energy", "joint", -16800, day=18),
    Recurring(("Telenet",), "internet", "joint", -8400, day=12),
    Recurring(("Mobile Vikings",), "internet", "joint", -1500, day=5),
    Recurring(("Kosten zichtrekening",), "bank_fees", "joint", -250, day=1),
    Recurring(("Ethias",), "home_insurance", "joint", -4680, day=6),
    Recurring(("AG Insurance",), "hospital_insurance", "joint", -3120, day=3),
    Recurring(("Netflix",), "streaming", "joint", -1349, day=8),
    Recurring(("Spotify",), "streaming", "visa", -1799, day=21),
    Recurring(("De Watergroep",), "water", "joint", -3600, day=20),
    # Everyday spending on the daily account.
    Recurring(("Colruyt", "Delhaize", "Aldi", "Lidl"), "groceries", "daily", -7800, weekday=5, spread=0.35),
    Recurring(("Carrefour Express", "Albert Heijn", "Bakkerij"), "groceries", "daily", -2400, weekday=2, spread=0.4),
    Recurring(
        ("Frituur 't Pleintje", "Domino's Pizza", "Takeaway.com"),
        "takeaway", "daily", -3200, weekday=4, every_other_week=True, spread=0.25,
    ),
    Recurring(("TotalEnergies",), "fuel", "daily", -6200, day=7, spread=0.15),
    Recurring(("TotalEnergies",), "fuel", "daily", -5800, day=22, spread=0.15),
    Recurring(("Shell Recharge",), "fuel", "daily", -1400, day=14, spread=0.3),
    Recurring(("Multipharma",), "pharmacy", "daily", -2100, day=11, spread=0.4),
    Recurring(("Action", "Hubo", "Kruidvat"), "household_goods", "daily", -1800, day=16, spread=0.5),
    Recurring(("Basisschool De Regenboog",), "school", "joint", -3800, day=4, spread=0.3),
    Recurring(("Zakgeld Lena",), "pocket_money", "daily", -2000, day=1),
    Recurring(("Zooplus",), "cat", "visa", -2400, day=13, spread=0.1),
    Recurring(("NMBS",), "public_transport", "daily", -1240, day=17),
    Recurring(("Standaard Boekhandel", "Fnac", "Koffiebar"), "spending", "daily", -2800, day=9, spread=0.4),
    Recurring(("Standaard Boekhandel", "Fnac", "Koffiebar"), "spending", "daily", -2800, day=23, spread=0.4),
    Recurring(("Bol.com",), "household_goods", "visa", -2900, day=19, spread=0.5),
)

# Expected income, recognised by its category: (name, category, day, cents),
# as the history pays it. The salaries stay more than 25% apart, so one is
# never recognised as the other - see openspec/specs/forecasting.
EXPECTED_INCOME = (
    ("Salary Noordkade Logistics", "salary", 25, 248000),
    ("Salary Atelier Verhulst", "salary", 28, 196000),
    ("Child benefit", "child_benefit", 9, 37240),
)

# One-offs: (months back, day, account, payee, category, cents).
ONE_OFFS = (
    # Booked before envelopes start, so it does not weigh on the Holidays pot.
    (4, 3, "visa", "Ryanair", "holidays", -64800),
    (4, 4, "visa", "Booking.com", "holidays", -119200),
    (3, 10, "joint", "Zwemclub De Dolfijn", "sports_club", -13500),
    (3, 15, "daily", "Restaurant De Molen", "restaurant", -6850),
    (3, 20, "visa", "Ibis Gent Centrum", "tab_work", -11800),
    (2, 6, "joint", "Noordkade Logistics NV onkosten", "tab_work", 11800),
    (2, 9, "daily", "JBC", "clothing_kids", -6490),
    (2, 12, "daily", "Tandarts", "dentist", -8500),
    (2, 13, "joint", "Mutualiteit terugbetaling", "dentist", 5100),
    (2, 14, "visa", "IKEA", "furniture", -12900),
    (2, 18, "visa", "Ticketmaster", "tab_neighbours", -8500),
    (2, 24, "daily", "Standaard Boekhandel", "gifts", -2450),
    (1, 8, "visa", "Zalando", "clothing_adults", -8995),
    (1, 11, "daily", "Aveve", "garden", -4580),
    (1, 15, "joint", "Overschrijving buren", "tab_neighbours", 4000),
    (1, 16, "daily", "Huisartsenpraktijk De Linde", "doctor", -3000),
    (1, 17, "visa", "Bol.com", "gifts", -3499),
    (1, 20, "daily", "Decathlon", "hobbies", -4299),
    (1, 27, "daily", "Restaurant Het Anker", "restaurant", -5400),
)

# The mortgage: started years ago, set up in the app when history begins.
MORTGAGE = {
    "principal_cents": 21000000,
    "annual_rate": Decimal("2.3500"),
    "term_months": 300,
    "years_running": 6,
    "day": 2,
}


# --- Building it ------------------------------------------------------------


def _months_back(month, count):
    for _ in range(count):
        month = (month - timedelta(days=1)).replace(day=1)
    return month


def _next_month(month):
    return (month + timedelta(days=32)).replace(day=1)


def _on(month, day):
    """`day` in `month`, or the month's last day when it is shorter."""
    return month.replace(day=min(day, calendar.monthrange(month.year, month.month)[1]))


def _vary(rng, cents, spread):
    if not spread:
        return cents
    return round(cents * (1 + rng.uniform(-spread, spread)))


def _dates(item, month):
    if item.day is not None:
        return [_on(month, item.day)]
    days = [
        month.replace(day=d)
        for d in range(1, calendar.monthrange(month.year, month.month)[1] + 1)
        if month.replace(day=d).weekday() == item.weekday
    ]
    return days[::2] if item.every_other_week else days


def _seed_rows(today):
    month = today.replace(day=1)
    history_start = _months_back(month, HISTORY_MONTHS)

    accounts = {
        key: Account.objects.create(name=name, account_type=kind, starting_balance_cents=cents)
        for key, (name, kind, cents) in ACCOUNTS.items()
    }
    cats = _categories()
    _rules(cats, today, history_start)

    def add(account, on, payee, cents, category=None, **fields):
        return Transaction.objects.create(
            account=accounts[account], date=on, amount_cents=cents, payee=payee,
            category=cats[category] if category else None, **fields,
        )

    late_day = today.day - 3 if today.day > 3 else 1
    filling = history_start
    back = HISTORY_MONTHS
    while filling <= month:
        rng = random.Random(f"{RANDOM_SEED}:{back}")
        for item in RECURRING:
            for on in _dates(item, filling):
                if on <= today:
                    add(item.account, on, rng.choice(item.payees), _vary(rng, item.cents, item.spread), item.category)
        # Disney+ is paid on its day, except this month: the bill is late.
        if filling < month:
            add("joint", _on(filling, late_day), "Disney+", -999, "streaming")
        _own_moves(add, filling, today, back, rng)
        filling = _next_month(filling)
        back -= 1

    for months_back, day, account, payee, category, cents in ONE_OFFS:
        on = _on(_months_back(month, months_back), day)
        add(account, on, payee, cents, category)
    # A garage bill this month takes Car maintenance below zero: the only pot
    # that is.
    add("daily", month.replace(day=min(2, today.day)), "Garage Autopoint", -38500, "car_maintenance")

    _visa_payoffs(add, accounts, history_start, month, today)
    _split_receipt(add, cats, month, today)
    _mortgage(accounts, cats, history_start, today)
    _review_items(add, cats, today)
    for name, category, day, cents in EXPECTED_INCOME:
        ExpectedItem.objects.create(
            name=name, direction=ExpectedItem.Direction.IN, amount_cents=cents, day=day, category=cats[category]
        )

    # Envelopes started three months back, each month filled as its rules
    # propose - see openspec/specs/demo-environment.
    start = _months_back(month, ENVELOPE_MONTHS)
    BudgetSettings.objects.update_or_create(defaults={"start_month": start})
    set_fill(cats["emergency"], start, EMERGENCY_AT_START)
    filling = start
    while filling <= month:
        fill_all(filling)
        filling = _next_month(filling)


def _categories():
    cats = {}
    for key, (name, parent, kind, extra) in CATEGORIES.items():
        fields = dict(extra)
        if "condition_reserve" in fields:
            fields["condition_reserve"] = cats[fields["condition_reserve"]]
        cats[key] = Category.objects.create(
            name=name, parent=cats[parent] if parent else None, budget_kind=kind, **fields
        )
    return cats


def _rules(cats, today, history_start):
    for key, (cents, cap) in LIMITS.items():
        CategoryLimit.objects.create(category=cats[key], limit_cents=cents, cap_cents=cap)
    for key, cents in YEARLY.items():
        YearlyBudget.objects.create(category=cats[key], from_year=today.year, amount_cents=cents)
    for key, (cents, ahead, day) in TARGETS.items():
        due = today.replace(day=1)
        for _ in range(ahead):
            due = _next_month(due)
        YearlyBudget.objects.create(
            category=cats[key], from_year=today.year, amount_cents=cents, due_month=due.month, due_day=day
        )
    late_day = today.day - 3 if today.day > 3 else 1
    for key, name, day, cents in BILLS:
        Bill.objects.create(
            category=cats[key], name=name, day=day or late_day, amount_cents=cents,
            from_month=_months_back(history_start, 2),
        )


def _move(add, source, target, on, cents, payee_out, payee_in):
    """Money between two of the household's own accounts: both bank lines,
    linked as one transfer."""
    out = add(source, on, payee_out, -cents)
    into = add(target, on, payee_in, cents)
    transfers.link_pair(out, into)


def _own_moves(add, month, today, back, rng):
    """The monthly moves after payday: money for the daily account, the
    monthly saving and the pension savings plan."""
    daily_on = _on(month, 26)
    if daily_on <= today:
        cents = 95000 + rng.choice((0, 5000, 10000))
        _move(add, "joint", "daily", daily_on, cents, "Naar dagelijkse rekening", "Van gezamenlijke rekening")
    savings_on = _on(month, 27)
    if savings_on <= today:
        _move(add, "joint", "savings", savings_on, 40000, "Maandelijks sparen", "Van gezamenlijke rekening")
    pension_on = _on(month, 20)
    if pension_on <= today:
        # An external transfer: the budget side keeps its category, so it
        # counts as saving.
        payment = add("joint", pension_on, "Pensioensparen", -8000, "pension")
        transfers.link_transfer(payment, Account.objects.get(name=ACCOUNTS["pension"][0]))


def _visa_payoffs(add, accounts, history_start, month, today):
    """The credit card is paid off on the 5th from the joint account, for
    what it spent the month before."""
    visa = accounts["visa"]
    paying = _next_month(history_start)
    while paying <= month:
        on = _on(paying, 5)
        if on > today:
            break
        previous = _months_back(paying, 1)
        spent = -sum(
            Transaction.objects.filter(
                account=visa, date__gte=previous, date__lt=paying, amount_cents__lt=0
            ).values_list(
                "amount_cents", flat=True
            )
        )
        if spent > 0:
            _move(add, "joint", "visa", on, spent, "Afrekening Visa", "Betaling Visa")
        paying = _next_month(paying)


def _split_receipt(add, cats, month, today):
    """A supermarket receipt last month, part food and part household goods."""
    on = _on(_months_back(month, 1), 6)
    receipt = add("daily", on, "Colruyt", -11240)
    splits.save_split(
        receipt,
        [
            splits.SplitLine(amount_cents=-8490, category=cats["groceries"]),
            splits.SplitLine(amount_cents=-2750, category=cats["household_goods"], notes="Detergent and batteries"),
        ],
    )


def _mortgage(accounts, cats, history_start, today):
    """A mortgage running for years, set up in the app when history begins.
    Its installments are paid on the 2nd from the joint account and matched
    to the schedule."""
    first = _months_back(history_start, MORTGAGE["years_running"] * 12).replace(day=MORTGAGE["day"])
    terms = {
        "principal_cents": MORTGAGE["principal_cents"],
        "annual_rate": MORTGAGE["annual_rate"],
        "term_months": MORTGAGE["term_months"],
        "first_payment_date": first,
    }
    for installment in loans.compute_schedule(**terms):
        if installment.date < history_start:
            continue
        if installment.date > today:
            break
        Transaction.objects.create(
            account=accounts["joint"], date=installment.date, amount_cents=-installment.payment_cents,
            payee="Hypotheek aflossing",
        )
    loan = loans.set_up_loan(
        accounts["mortgage"], history_start, paid_from=accounts["joint"], payment_category=cats["mortgage"], **terms
    )
    loans.sync_loan(loan, today)


def _review_items(add, cats, today):
    """A few recent rows waiting in Review: a guess from history, a shop
    nothing guessed, and the two sides of a move between own accounts that
    nobody has marked as a transfer yet."""
    month = today.replace(day=1)
    add(
        "daily", today, "Colruyt", -6420, "groceries", category_confirmed=False,
        category_source=Transaction.CategorySource.HISTORY,
    )
    yesterday = max(month, today - timedelta(days=1))
    add("daily", yesterday, "SumUp *Marktkraam", -1450)
    two_days = max(month, today - timedelta(days=2))
    add("savings", two_days, "Naar dagelijkse rekening", -15000)
    add("daily", two_days, "Van spaarrekening", 15000)
