from budgets.fixtures import make_limit
from datetime import date, datetime, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from households.testing import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from budgets.models import BudgetSettings, Category, CategoryLimit, PotFill, YearlyBudget
from imports.models import ImportSession
from transactions import covered
from transactions.models import Transaction
from transactions.splits import SplitLine, save_split
from transactions.transfers import link_transfer

TODAY = date(2026, 10, 24)


@patch("reports.views._today", lambda: TODAY)
class OverviewTests(TestCase):
    """The overview scenarios in openspec/specs/overview, at the API."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="u", password="x"))
        self.joint = Account.objects.create(name="Joint", account_type="checking", starting_balance_cents=0)
        self.savings = Account.objects.create(name="Savings", account_type="savings", starting_balance_cents=0)
        self.groceries = Category.objects.create(name="Groceries")
        self.restaurants = Category.objects.create(name="Restaurants")
        self.repairs = Category.objects.create(name="Repairs")
        self.income = Category.objects.create(name="Income")

    def txn(self, amount_cents, day, month=10, category=None, account=None, payee="bank line", **kwargs):
        return Transaction.objects.create(
            account=account or self.joint,
            date=date(2026, month, day),
            amount_cents=amount_cents,
            payee=payee,
            category=category,
            **kwargs,
        )

    def limit(self, category, cents, month=None):
        make_limit(category=category, month=month, limit_cents=cents)

    def get(self, month="2026-10"):
        return self.client.get(reverse("report-overview"), {"month": month})

    def body(self, **kwargs):
        response = self.get(**kwargs)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    # --- balance ---

    def test_total_and_per_account_balances(self):
        self.txn(240000, 1, category=self.income)
        self.txn(-119000, 3, category=self.groceries)
        self.txn(50000, 4, account=self.savings, category=self.income)

        body = self.body()

        self.assertEqual(
            [(a["name"], a["balance_cents"]) for a in body["accounts"]],
            [("Joint", 121000), ("Savings", 50000)],
        )
        self.assertEqual(body["balance_cents"], 171000)
        self.assertEqual(body["in_out"], {"in_cents": 290000, "out_cents": 119000})

    def test_the_months_change_leaves_out_transfers_and_tabs(self):
        tabs = Category.objects.create(name="Tabs", is_tab_group=True)
        jan = Category.objects.create(name="Jan", parent=tabs)
        self.txn(240000, 1, category=self.income)
        self.txn(-119000, 3, category=self.groceries)
        link_transfer(self.txn(-50000, 5), self.savings)
        self.txn(-3000, 6, category=jan)
        self.txn(-1000, 30, month=9)

        body = self.body()

        self.assertEqual(body["balance_cents"], 240000 - 119000 - 3000 - 1000)
        self.assertEqual(body["in_out"], {"in_cents": 240000, "out_cents": 119000})

    def test_a_transfer_between_accounts_changes_nothing(self):
        self.txn(100000, 1, month=9)
        before = self.body()["balance_cents"]
        link_transfer(self.txn(-50000, 5), self.savings)

        body = self.body()

        self.assertEqual(body["balance_cents"], before)
        self.assertEqual(body["in_out"], {"in_cents": 0, "out_cents": 0})

    def test_archived_accounts_are_left_out(self):
        old = Account.objects.create(name="Old", account_type="checking", starting_balance_cents=50000, archived=True)

        body = self.body()

        self.assertNotIn(old.id, [a["id"] for a in body["accounts"]])
        self.assertEqual(body["balance_cents"], 0)

    # --- budget ---


    # --- needs attention ---


    def test_review_and_uncategorized_counts(self):
        self.txn(-1000, 3, category=self.groceries, category_confirmed=False, category_source="history")
        self.txn(-2000, 4)
        self.txn(-3000, 5, month=1)

        attention = self.body()["attention"]

        self.assertEqual((attention["review_count"], attention["uncategorized_count"]), (1, 2))

    def test_last_import_date_per_account(self):
        self.assertEqual([a["last_import_date"] for a in self.body()["accounts"]], [None, None])

        for status, day in ((ImportSession.Status.COMMITTED, 12), (ImportSession.Status.COMMITTED, 3),
                            (ImportSession.Status.PENDING, 20)):
            session = ImportSession.objects.create(account=self.joint, file_format="csv", raw_content="", status=status)
            session.imported_accounts.add(self.joint)
            ImportSession.objects.filter(pk=session.pk).update(
                updated_at=datetime(2026, 10, day, 10, tzinfo=dt_timezone.utc)
            )

        accounts = {a["name"]: a["last_import_date"] for a in self.body()["accounts"]}
        self.assertEqual(accounts, {"Joint": "2026-10-12", "Savings": None})

    def test_the_pocket_account_is_imported_too(self):
        session = ImportSession.objects.create(
            account=self.joint, file_format="csv", raw_content="", status=ImportSession.Status.COMMITTED
        )
        session.imported_accounts.set([self.joint, self.savings])
        ImportSession.objects.filter(pk=session.pk).update(updated_at=datetime(2026, 10, 24, 10, tzinfo=dt_timezone.utc))

        accounts = {a["name"]: a["last_import_date"] for a in self.body()["accounts"]}
        self.assertEqual(accounts, {"Joint": "2026-10-24", "Savings": "2026-10-24"})

        # --- recent ---

    def test_last_eight_with_a_split_listed_once(self):
        for day in range(1, 11):
            self.txn(-100 * day, day, payee=f"p{day}")
        dinner = self.txn(-6000, 20, payee="Pizzeria")
        save_split(dinner, [SplitLine(-3000, category=self.restaurants), SplitLine(-3000)])
        self.txn(-500, 15, payee="other account", account=self.savings)

        recent = self.body()["recent"]

        self.assertEqual(
            [r["payee"] for r in recent], ["Pizzeria", "other account"] + [f"p{d}" for d in range(10, 4, -1)]
        )
        self.assertEqual((recent[0]["part_count"], recent[0]["category_label"]), (2, None))
        self.assertEqual((recent[0]["account_name"], recent[1]["account_name"]), ("Joint", "Savings"))

    def test_a_transfer_shows_once(self):
        for day in range(1, 11):
            self.txn(-100 * day, day, payee=f"p{day}")
        link_transfer(self.txn(-50000, 20, payee="to savings"), self.savings)

        recent = self.body()["recent"]

        self.assertEqual(len(recent), 8)
        self.assertEqual(
            (recent[0]["payee"], recent[0]["account_name"], recent[0]["transfer_account_name"], recent[0]["amount_cents"]),
            ("to savings", "Joint", "Savings", -50000),
        )
        self.assertNotIn(50000, [r["amount_cents"] for r in recent])

    def test_a_transfer_from_an_archived_account_keeps_its_incoming_leg(self):
        old = Account.objects.create(name="Old", account_type="checking", starting_balance_cents=0)
        link_transfer(self.txn(-50000, 20, account=old, payee="closing"), self.joint)
        old.archived = True
        old.save()

        recent = self.body()["recent"]

        self.assertEqual([(r["account_name"], r["amount_cents"]) for r in recent], [("Joint", 50000)])

    def test_recent_labels(self):
        supermarket = Category.objects.create(name="Supermarket", parent=self.groceries)
        tabs = Category.objects.create(name="Tabs", is_tab_group=True)
        jan = Category.objects.create(name="Jan", parent=tabs)
        self.txn(-100, 1, category=supermarket)
        self.txn(-100, 2, category=jan)
        link_transfer(self.txn(-100, 3), self.savings)

        rows = {r["date"]: r for r in self.body()["recent"]}

        self.assertEqual((rows["2026-10-01"]["category_label"], rows["2026-10-01"]["is_tab"]), ("Groceries / Supermarket", False))
        self.assertEqual((rows["2026-10-02"]["category_label"], rows["2026-10-02"]["is_tab"]), ("Tabs / Jan", True))
        self.assertEqual(rows["2026-10-03"]["transfer_account_name"], "Savings")

    # --- errors ---

    def test_bad_or_missing_month(self):
        self.assertEqual(self.get(month="2026-13").status_code, 400)
        self.assertEqual(self.client.get(reverse("report-overview")).status_code, 400)

    # --- net worth change ---

    def test_net_worth_change_this_month(self):
        self.txn(500000, 1, month=9)
        self.txn(124000, 3)
        self.assertEqual(self.body()["net_worth_change_cents"], 124000)

    def test_net_worth_change_in_a_past_month(self):
        self.txn(500000, 1, month=8)
        self.txn(-30000, 3, month=9)
        self.txn(90000, 3)
        self.assertEqual(self.body(month="2026-09")["net_worth_change_cents"], -30000)

    def test_net_worth_change_counts_a_transfer_as_nothing(self):
        self.txn(500000, 1, month=9)
        link_transfer(self.txn(-1000, 3), self.savings)
        self.assertEqual(self.body()["net_worth_change_cents"], 0)

    def test_no_net_worth_change_without_an_earlier_month_end(self):
        self.txn(500000, 1)
        self.assertIsNone(self.body()["net_worth_change_cents"])


@patch("reports.views._today", lambda: TODAY)
class OverviewTierTests(TestCase):
    """The overview spec's "Everyday money and net worth", at the API."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="u", password="x"))

    def account(self, name, account_type, cents):
        return Account.objects.create(name=name, account_type=account_type, starting_balance_cents=cents)

    def body(self):
        response = self.client.get(reverse("report-overview"), {"month": "2026-10"})
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_everyday_savings_and_a_house(self):
        self.account("House", "property", 29500000)
        self.account("Revolut", "checking", 120000)
        self.account("Spaarrekening", "savings", 228200)
        body = self.body()
        self.assertEqual(body["everyday_cents"], 120000)
        self.assertEqual(body["balance_cents"], 29848200)
        self.assertEqual(
            body["tiers"],
            [
                {"tier": "everyday", "balance_cents": 120000},
                {"tier": "savings", "balance_cents": 228200},
                {"tier": "property", "balance_cents": 29500000},
            ],
        )
        self.assertEqual([a["name"] for a in body["accounts"]], ["Revolut", "Spaarrekening", "House"])
        self.assertEqual(body["accounts"][2]["tier"], "property")

    def test_a_mortgage_lowers_net_worth(self):
        self.account("House", "property", 29500000)
        self.account("Revolut", "checking", 120000)
        self.account("Spaarrekening", "savings", 228200)
        self.account("Mortgage", "loan", -18734000)
        body = self.body()
        self.assertEqual(body["tiers"][-1], {"tier": "loans", "balance_cents": -18734000})
        self.assertEqual(body["balance_cents"], 11114200)

    def test_only_everyday_accounts(self):
        self.account("Revolut", "checking", 120000)
        self.account("Wallet", "cash", 5000)
        body = self.body()
        self.assertEqual(body["tiers"], [{"tier": "everyday", "balance_cents": 125000}])
        self.assertEqual(body["everyday_cents"], body["balance_cents"])

    def test_archived_accounts_dont_count(self):
        self.account("Revolut", "checking", 120000)
        house = self.account("House", "property", 29500000)
        house.archived = True
        house.save()
        body = self.body()
        self.assertEqual([t["tier"] for t in body["tiers"]], ["everyday"])
        self.assertEqual(body["balance_cents"], 120000)

    def test_last_value_date(self):
        from transactions.adjustments import set_value

        revolut = self.account("Revolut", "checking", 120000)
        house = self.account("House", "property", 29500000)
        set_value(house, date(2026, 9, 1), 30000000)
        set_value(house, date(2026, 10, 1), 31000000)
        accounts = {a["id"]: a for a in self.body()["accounts"]}
        self.assertEqual(accounts[house.id]["last_value_date"], "2026-10-01")
        self.assertIsNone(accounts[revolut.id]["last_value_date"])

    def test_value_adjustments_are_left_out_of_recent(self):
        from transactions.adjustments import set_value

        revolut = self.account("Revolut", "checking", 120000)
        house = self.account("House", "property", 29500000)
        Transaction.objects.create(account=revolut, date=date(2026, 10, 2), amount_cents=-500, payee="Bakery")
        set_value(house, date(2026, 10, 20), 31000000)
        recent = self.body()["recent"]
        self.assertEqual([r["payee"] for r in recent], ["Bakery"])


@patch("reports.views._today", lambda: TODAY)
class CoveredEntryRecentTests(TestCase):
    """"A covered entry shows once" in the overview spec."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="u", password="x"))
        self.joint = Account.objects.create(name="Joint", account_type="checking", starting_balance_cents=0)
        Transaction.objects.create(account=self.joint, date=date(2026, 10, 3), amount_cents=-1000, payee="Pizzeria")
        takeout = Category.objects.create(name="Takeout")
        tabs = Category.objects.create(name="Tabs", is_tab_group=True)
        self.sarah = Category.objects.create(name="Sarah", parent=tabs)
        covered.create(self.sarah, covered.CoveredInput(date(2026, 10, 11), "Sushi Palace", 1500, takeout))

    def test_listed_once_by_its_cost(self):
        recent = self.client.get(reverse("report-overview"), {"month": "2026-10"}).json()["recent"]

        self.assertEqual(
            [(r["payee"], r["amount_cents"], r["account_name"], r["paid_by_tab"], r["category_label"]) for r in recent],
            [("Sushi Palace", -1500, "Paid by Sarah", self.sarah.pk, "Takeout"), ("Pizzeria", -1000, "Joint", None, None)],
        )

    def test_counts_as_money_out(self):
        body = self.client.get(reverse("report-overview"), {"month": "2026-10"}).json()

        self.assertEqual(body["in_out"], {"in_cents": 0, "out_cents": 2500})
        self.assertEqual(body["balance_cents"], -1000)


@patch("reports.views._today", lambda: TODAY)
@patch("budgets.utils.today", lambda: TODAY)
class EnvelopesTileTests(TestCase):
    """The envelopes tile and Needs attention's envelope items - see
    openspec/specs/overview."""

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="u", password="x"))
        BudgetSettings.objects.update_or_create(defaults={"start_month": date(2026, 8, 1)})
        self.joint = Account.objects.create(name="Joint", account_type="checking", starting_balance_cents=100000)
        self.groceries = Category.objects.create(name="Groceries")
        make_limit(category=self.groceries, limit_cents=80000)
        self.medical = Category.objects.create(name="Medical", budget_kind=Category.BudgetKind.MANUAL)

    def txn(self, cents, on, category=None):
        return Transaction.objects.create(account=self.joint, date=on, amount_cents=cents, payee="x", category=category)

    def fill(self, category, month, cents):
        PotFill.objects.create(category=category, month=month, amount_cents=cents)

    def body(self, month="2026-10"):
        return self.client.get(reverse("report-overview"), {"month": month}).json()

    def test_a_normal_month(self):
        self.fill(self.groceries, date(2026, 10, 1), 80000)
        self.txn(-24100, date(2026, 10, 3), self.groceries)
        tile = self.body()["envelopes"]
        self.assertEqual(
            tile,
            {"started": True, "start_month": "2026-08-01", "to_assign_cents": 100000 - 80000, "shortfall_cents": 0,
             "waiting_cents": 0, "filled_cents": 80000, "spent_cents": 24100, "uncategorized_cents": 0},
        )

    def test_same_figures_as_the_budgets_page(self):
        self.fill(self.groceries, date(2026, 10, 1), 80000)
        self.txn(-8500, date(2026, 10, 3))
        headline = self.client.get(reverse("envelopes"), {"month": "2026-10"}).json()["headline"]
        tile = self.body()["envelopes"]
        for key in ("to_assign_cents", "shortfall_cents", "waiting_cents", "filled_cents", "spent_cents"):
            self.assertEqual(tile[key], headline[key], key)

    def test_short(self):
        self.fill(self.groceries, date(2026, 10, 1), 120000)
        self.txn(-12000, date(2026, 10, 3), self.medical)
        tile = self.body()["envelopes"]
        # Money 880, pots 1,200 and -120: To assign -200 and Medical -120.
        self.assertEqual((tile["to_assign_cents"], tile["shortfall_cents"]), (-20000, 32000))

    def test_waiting_for_a_category(self):
        self.txn(-8500, date(2026, 10, 3))
        self.assertEqual(self.body()["envelopes"]["waiting_cents"], -8500)

    def test_not_started_yet(self):
        BudgetSettings.objects.update(start_month=None)
        self.txn(-8500, date(2026, 10, 3), self.groceries)
        self.assertEqual(self.body()["envelopes"], {"started": False, "start_month": None, "spent_cents": 8500,
                                                     "uncategorized_cents": 0})

    def test_everything_that_needs_attention(self):
        self.fill(self.groceries, date(2026, 8, 1), 130000)
        tax = Category.objects.create(name="Property tax", budget_kind=Category.BudgetKind.TARGET)
        YearlyBudget.objects.create(category=tax, from_year=2026, amount_cents=40000, due_month=11, due_day=1)
        self.fill(tax, date(2026, 10, 1), 32000)
        self.txn(-12000, date(2026, 10, 3), self.medical)
        attention = self.body()["attention"]
        self.assertEqual(attention["shortfall"]["months"], 2)
        self.assertEqual([i["category_name"] for i in attention["below_zero"]], ["Medical"])
        self.assertEqual([(i["category_name"], i["short_cents"], i["days"]) for i in attention["by_date"]],
                         [("Property tax", 8000, 8)])

    def test_nothing_to_do(self):
        attention = self.body()["attention"]
        self.assertEqual(
            (attention["shortfall"], attention["below_zero"], attention["by_date"], attention["bills"]),
            (None, [], [], []),
        )

    def test_a_past_month(self):
        self.txn(-3000, date(2026, 9, 6), self.medical)
        self.fill(self.medical, date(2026, 10, 1), 3000)
        below = self.body(month="2026-09")["attention"]["below_zero"]
        self.assertEqual([(i["category_name"], i["below_cents"]) for i in below], [("Medical", 3000)])
