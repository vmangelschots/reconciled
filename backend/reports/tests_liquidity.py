"""The Liquidity view's figures - the scenarios of
openspec/specs/liquidity-report."""

from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from budgets.envelopes import money_split, month_end_splits, pot_of, reserves_of
from budgets.models import BudgetSettings, Category, CategoryLimit, IncomeLine, PotFill, YearPlan
from budgets.summary import budgeted_categories
from households.testing import TestCase
from transactions.models import Transaction

JAN = date(2027, 1, 1)


def m(month, year=2027):
    return date(year, month, 1)


class LiquidityTestCase(TestCase):
    today = date(2027, 4, 10)

    def setUp(self):
        for target in ("reports.views._today", "budgets.utils.today"):
            patcher = patch(target, lambda: self.today)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="watcher", password="x"))
        self.crelan = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=0)
        self.set_start(JAN)

    def set_start(self, month):
        settings = BudgetSettings.load()
        settings.start_month = month
        settings.save()

    def txn(self, cents, on, category=None, account=None):
        return Transaction.objects.create(
            account=account or self.crelan, date=on, amount_cents=cents, payee="x", category=category
        )

    def fill(self, category, month, cents):
        PotFill.objects.update_or_create(category=category, month=month, defaults={"amount_cents": cents})

    def get(self, start, end):
        response = self.client.get(reverse("report-liquidity"), {"start": start, "end": end})
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()


class NetWorthTests(LiquidityTestCase):
    def setUp(self):
        super().setUp()
        self.portfolio = Account.objects.create(name="Portfolio", account_type="investment", starting_balance_cents=0)
        self.mortgage = Account.objects.create(name="Mortgage", account_type="loan", starting_balance_cents=0)
        self.txn(11000000, date(2027, 1, 2))
        self.txn(-20000000, date(2027, 1, 2), account=self.mortgage)
        self.txn(20000000, date(2027, 1, 3), account=self.portfolio)

    def test_sources_add_up(self):
        self.txn(30000, date(2027, 3, 5))
        self.txn(49000, date(2027, 3, 6), account=self.portfolio)
        self.txn(45097, date(2027, 3, 7), account=self.mortgage)
        march = self.get("2027-02", "2027-03")["net_worth"][-1]
        self.assertEqual(march["change_cents"], 124097)
        self.assertEqual(march["tiers"], {"liquid": 30000, "investments": 49000, "property": 0, "loans": 45097})
        self.assertEqual(sum(march["tiers"].values()), march["change_cents"])

    def test_the_current_month(self):
        self.txn(-5000, date(2027, 4, 3))
        april = self.get("2027-03", "2027-04")["net_worth"][-1]
        self.assertEqual((april["month"], april["change_cents"]), ("2027-04", -5000))

    def test_the_first_month_has_no_change(self):
        january = self.get("2027-01", "2027-01")["net_worth"][0]
        self.assertIsNone(january["change_cents"])
        self.assertIsNone(january["tiers"])

    def test_saving(self):
        pension = Category.objects.create(name="Pension", counts_as_saving=True)
        self.txn(-15000, date(2027, 3, 3), category=pension)
        self.assertEqual(self.get("2027-03", "2027-03")["net_worth"][0]["saving_cents"], 15000)

    def test_a_period_past_this_month(self):
        response = self.client.get(reverse("report-liquidity"), {"start": "2027-04", "end": "2027-05"})
        self.assertEqual(response.status_code, 400)


class FreeMoneyTests(LiquidityTestCase):
    def setUp(self):
        super().setUp()
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=2200000)
        self.electricity = Category.objects.create(name="Electricity")
        self.buffer = Category.objects.create(name="Buffer", is_reserve=True, reserve_goal_cents=2000000)
        self.fill(self.electricity, JAN, 600000)
        self.fill(self.buffer, JAN, 1400000)

    def test_earmarked_and_free(self):
        january = self.get("2027-01", "2027-01")["free"]["months"][0]
        self.assertEqual((january["earmarked_cents"], january["free_cents"]), (600000, 1600000))

    def test_spending_a_saved_up_pot(self):
        self.txn(-1000, date(2027, 1, 5))
        self.txn(-120000, date(2027, 3, 12), category=self.electricity)
        body = self.get("2027-02", "2027-03")
        self.assertEqual(body["net_worth"][-1]["tiers"]["liquid"], -120000)
        february, march = body["free"]["months"]
        self.assertEqual(march["free_cents"], february["free_cents"])
        self.assertEqual(february["earmarked_cents"] - march["earmarked_cents"], 120000)

    def test_before_the_start(self):
        body = self.get("2026-04", "2027-03")
        self.assertEqual([r["month"] for r in body["free"]["months"]], ["2027-01", "2027-02", "2027-03"])
        self.assertEqual(body["free"]["start_month"], "2027-01")

    def test_the_reserves(self):
        bond = Account.objects.create(name="Bond 2027", account_type="investment", starting_balance_cents=600000)
        self.buffer.reserve_links.create(account=bond)
        reserve = self.get("2027-01", "2027-03")["free"]["reserves"][0]
        self.assertEqual(
            (reserve["name"], reserve["total_cents"], reserve["below_cents"]), ("Buffer", 2000000, 0)
        )

    def test_month_ends_match_a_pass_per_month(self):
        """The grouped queries give money_split's figures at each month end."""
        savings = Account.objects.create(name="Savings", account_type="savings", starting_balance_cents=50000)
        tabs = Category.objects.create(name="Tabs", is_tab_group=True)
        anna = Category.objects.create(name="Anna", parent=tabs)
        self.txn(-120000, date(2027, 2, 12), category=self.electricity)
        self.txn(-3000, date(2027, 2, 14))
        self.txn(-2500, date(2027, 3, 2), category=anna)
        self.txn(10000, date(2027, 3, 9), account=savings)
        self.fill(self.electricity, m(3), 20000)
        categories = list(budgeted_categories().select_related("parent"))
        mapping = pot_of(categories)
        reserve_ids = {r.id for r in reserves_of(categories, mapping)}
        months = [JAN, m(2), m(3)]
        batched = month_end_splits(JAN, mapping, reserve_ids, months)
        for month in months:
            with self.subTest(month=month):
                one = money_split(JAN, mapping, reserve_ids, month)
                self.assertEqual(
                    {k: v for k, v in batched[month].items() if k != "balances"},
                    {k: v for k, v in one.items() if k != "balances"},
                )
                self.assertEqual(
                    {k: v for k, v in batched[month]["balances"].items() if v},
                    {k: v for k, v in one["balances"].items() if v},
                )


class PlanTests(LiquidityTestCase):
    today = date(2027, 10, 15)

    def setUp(self):
        super().setUp()
        self.set_start(m(10))
        self.salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)
        self.groceries = Category.objects.create(name="Groceries", budget_kind=Category.BudgetKind.ADD_MONTHLY)
        CategoryLimit.objects.create(category=self.groceries, limit_cents=350000)
        self.plan = YearPlan.objects.create(year=2027, kind=YearPlan.Kind.CURRENT)

    def income(self, cents):
        IncomeLine.objects.create(plan=self.plan, name="Salary", amount_cents=cents, category=self.salary)
        self.txn(cents, date(2027, 10, 1), category=self.salary)

    def plan_part(self):
        return self.get("2027-10", "2027-10")["plan"]

    def test_heading_down(self):
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=1650000)
        self.income(300000)
        self.fill(self.groceries, m(10), 350000)
        plan = self.plan_part()
        self.assertEqual(plan["free_cents"], 1600000)
        self.assertEqual(plan["heading_cents"], 1500000)

    def test_heading_up(self):
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=1570000)
        self.income(380000)
        self.fill(self.groceries, m(10), 350000)
        plan = self.plan_part()
        self.assertEqual(plan["free_cents"], 1600000)
        self.assertEqual(plan["heading_cents"], 1660000)

    def test_this_months_income_and_fills_still_to_come(self):
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=1600000)
        IncomeLine.objects.create(plan=self.plan, name="Salary", amount_cents=300000, category=self.salary)
        plan = self.plan_part()
        # October: 3,000 still to come, 3,500 still to fill.
        self.assertEqual(plan["heading_cents"], 1600000 + 300000 - 350000 + 2 * (300000 - 350000))

    def test_a_month_that_takes_more_than_comes_in(self):
        self.set_start(JAN)
        CategoryLimit.objects.filter(category=self.groceries).update(limit_cents=290000)
        insurance = Category.objects.create(name="Car insurance", budget_kind=Category.BudgetKind.ADD_MONTHLY)
        CategoryLimit.objects.create(category=insurance, month=m(3), limit_cents=120000)
        IncomeLine.objects.create(plan=self.plan, name="Salary", amount_cents=320000, category=self.salary)
        months = {r["month"]: r for r in self.plan_part()["months"]}
        march = months["2027-03"]
        self.assertEqual((march["income_cents"], march["fills_cents"], march["difference_cents"]), (320000, 410000, -90000))
        self.assertEqual(months["2027-04"]["difference_cents"], 30000)

    def test_no_income_lines(self):
        plan = self.plan_part()
        self.assertFalse(plan["has_income"])
        self.assertIsNone(plan["heading_cents"])
        self.assertEqual(plan["months"][9]["fills_cents"], 350000)
        self.assertIsNone(plan["months"][9]["income_cents"])

    def test_a_yearly_amount_is_spread(self):
        clothing = Category.objects.create(name="Clothing", budget_kind=Category.BudgetKind.YEARLY)
        clothing.yearly_budgets.create(from_year=2027, amount_cents=120000)
        # Starting in October, 2027 holds three months of the year's amount.
        months = self.plan_part()["months"]
        self.assertEqual([r["fills_cents"] - 350000 for r in months[9:]], [10000, 10000, 10000])


class NoStartMonthTests(LiquidityTestCase):
    def test_no_start_month(self):
        self.set_start(None)
        self.txn(10000, date(2027, 3, 2))
        body = self.get("2027-03", "2027-03")
        self.assertEqual(len(body["net_worth"]), 1)
        self.assertIsNone(body["free"])
        self.assertIsNone(body["plan"])


