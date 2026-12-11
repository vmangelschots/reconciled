"""Reserve pots and saving marks on categories - the scenarios "Reserve pots"
and "A reserve's linked accounts" of openspec/specs/envelopes, and "Marking a
category as saving" of openspec/specs/budget-overview."""

from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from households.testing import TestCase

from budgets.fixtures import make_limit

from .models import BudgetSettings, Category, PotFill, ReserveAccount

JAN = date(2027, 1, 1)
TODAY = date(2027, 1, 10)


@patch("budgets.utils.today", lambda: TODAY)
class ReserveTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="saver", password="x"))
        settings = BudgetSettings.load()
        settings.start_month = JAN
        settings.save()
        self.crelan = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=0)
        self.savings = Account.objects.create(name="Spaarrekening", account_type="savings", starting_balance_cents=0)
        self.bond = Account.objects.create(name="Bond 2027", account_type="investment", starting_balance_cents=1000000)
        self.buffer = Category.objects.create(name="Buffer", budget_kind=Category.BudgetKind.SAVE_UP)
        make_limit(category=self.buffer, limit_cents=50000, cap_cents=1000000)

    def patch_category(self, category, body):
        return self.client.patch(reverse("category-detail", args=[category.id]), body, format="json")

    def mark(self, category=None, goal=2000000, accounts=None):
        body = {"is_reserve": True, "reserve_goal_cents": goal}
        if accounts is not None:
            body["reserve_account_ids"] = [a.id for a in accounts]
        return self.patch_category(category or self.buffer, body)


class ReservePotTests(ReserveTestCase):
    def test_the_household_buffer(self):
        response = self.mark(accounts=[self.bond])
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["is_reserve"])
        self.assertEqual(response.json()["reserve_goal_cents"], 2000000)
        self.assertEqual(response.json()["reserve_accounts"], [{"id": self.bond.id, "name": "Bond 2027"}])
        self.buffer.refresh_from_db()
        # It keeps its rule.
        self.assertEqual(self.buffer.budget_kind, Category.BudgetKind.SAVE_UP)

    def test_unmarking_keeps_fills_and_drops_goal_and_links(self):
        self.mark(accounts=[self.bond])
        PotFill.objects.create(category=self.buffer, month=JAN, amount_cents=50000)
        response = self.patch_category(self.buffer, {"is_reserve": False})
        self.assertEqual(response.status_code, 200)
        self.buffer.refresh_from_db()
        self.assertFalse(self.buffer.is_reserve)
        self.assertIsNone(self.buffer.reserve_goal_cents)
        self.assertFalse(ReserveAccount.objects.exists())
        self.assertEqual(self.buffer.budget_kind, Category.BudgetKind.SAVE_UP)
        self.assertTrue(PotFill.objects.filter(category=self.buffer).exists())

    def test_income_cant_be_a_reserve(self):
        salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)
        response = self.mark(salary)
        self.assertEqual(response.status_code, 400)
        self.assertIn("is_reserve", response.json())

    def test_a_covered_subcategory_cant_be_a_reserve(self):
        household = Category.objects.create(name="Household", covers_subcategories=True)
        cleaning = Category.objects.create(name="Cleaning", parent=household)
        response = self.mark(cleaning)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Household", response.json()["is_reserve"][0])

    def test_a_goal_is_needed(self):
        self.assertEqual(self.mark(goal=None).status_code, 400)
        self.assertEqual(self.mark(goal=0).status_code, 400)

    def test_becoming_income_drops_the_reserve(self):
        self.mark(accounts=[self.bond])
        response = self.client.put(reverse("category-set-budget", args=[self.buffer.id]), {"kind": "income"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.buffer.refresh_from_db()
        self.assertEqual(self.buffer.budget_kind, Category.BudgetKind.INCOME)
        self.assertFalse(self.buffer.is_reserve)
        self.assertFalse(ReserveAccount.objects.exists())

    def test_combining_drops_a_subcategory_reserve(self):
        house = Category.objects.create(name="House")
        repairs = Category.objects.create(name="Repairs", parent=house)
        self.assertEqual(self.mark(repairs, accounts=[self.bond]).status_code, 200)
        self.client.post(reverse("category-combine", args=[house.id]))
        repairs.refresh_from_db()
        self.assertFalse(repairs.is_reserve)
        self.assertFalse(ReserveAccount.objects.exists())


class LinkedAccountTests(ReserveTestCase):
    def test_a_budget_account_cant_be_linked(self):
        response = self.mark(accounts=[self.savings])
        self.assertEqual(response.status_code, 400)
        self.assertIn("reserve_account_ids", response.json())

    def test_an_archived_account_cant_be_linked(self):
        Account.objects.filter(pk=self.bond.pk).update(archived=True)
        self.assertEqual(self.mark(accounts=[self.bond]).status_code, 400)

    def test_an_account_counts_toward_one_reserve(self):
        self.mark(accounts=[self.bond])
        car = Category.objects.create(name="Car fund")
        response = self.mark(car, accounts=[self.bond])
        self.assertEqual(response.status_code, 400)
        self.assertIn("Buffer", response.json()["reserve_account_ids"][0])

    def test_relinking_the_same_reserve_is_fine(self):
        self.mark(accounts=[self.bond])
        self.assertEqual(self.mark(accounts=[self.bond]).status_code, 200)
        self.assertEqual(ReserveAccount.objects.count(), 1)

    def test_replacing_the_links(self):
        self.mark(accounts=[self.bond])
        response = self.mark(accounts=[])
        self.assertEqual(response.json()["reserve_accounts"], [])

    def test_archiving_drops_the_link(self):
        self.mark(accounts=[self.bond])
        response = self.client.post(reverse("account-archive", args=[self.bond.id]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ReserveAccount.objects.exists())


class CountsAsSavingTests(ReserveTestCase):
    def test_pension(self):
        pension = Category.objects.create(name="Pension")
        response = self.patch_category(pension, {"counts_as_saving": True})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["counts_as_saving"])

    def test_income_doesnt_count_as_saving(self):
        salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)
        self.assertEqual(self.patch_category(salary, {"counts_as_saving": True}).status_code, 400)


class FreeMoneyTests(ReserveTestCase):
    """"Free money": the household of the spec's scenarios, at the end of
    January 2027."""

    def setUp(self):
        super().setUp()
        from transactions.models import Transaction

        self.Transaction = Transaction
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=2200000)
        Category.objects.filter(pk=self.buffer.pk).update(is_reserve=True, reserve_goal_cents=2000000)
        self.buffer.refresh_from_db()
        self.electricity = Category.objects.create(name="Electricity")
        self.medical = Category.objects.create(name="Medical")
        PotFill.objects.create(category=self.buffer, month=JAN, amount_cents=1400000)
        PotFill.objects.create(category=self.electricity, month=JAN, amount_cents=600000)

    def split(self, month=JAN):
        from .envelopes import money_split, pot_of, reserves_of
        from .summary import budgeted_categories

        categories = list(budgeted_categories().select_related("parent"))
        mapping = pot_of(categories)
        return money_split(JAN, mapping, {r.id for r in reserves_of(categories, mapping)}, month)

    def spend(self, cents, category):
        self.Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 20), amount_cents=-cents, payee="x", category=category
        )

    def test_reserves_are_free(self):
        split = self.split()
        self.assertEqual((split["free_cents"], split["earmarked_cents"]), (1600000, 600000))

    def test_a_pot_below_zero(self):
        self.spend(12000, self.medical)
        self.assertEqual(self.split()["free_cents"], 1588000)

    def test_paying_out_of_a_pot(self):
        before = self.split()
        self.spend(600000, self.electricity)
        after = self.split()
        self.assertEqual(before["budget_cents"] - after["budget_cents"], 600000)
        self.assertEqual(before["earmarked_cents"] - after["earmarked_cents"], 600000)
        self.assertEqual(after["free_cents"], before["free_cents"])

    def test_today_counts_later_fills(self):
        PotFill.objects.create(category=self.electricity, month=date(2027, 2, 1), amount_cents=10000)
        self.assertEqual(self.split(month=None)["earmarked_cents"], 610000)
        self.assertEqual(self.split()["earmarked_cents"], 600000)

    def test_the_envelopes_response(self):
        headline = self.client.get(reverse("envelopes"), {"month": "2027-01"}).json()["headline"]
        self.assertEqual((headline["free_cents"], headline["earmarked_cents"]), (1600000, 600000))


class ReserveBelowGoalTests(ReserveTestCase):
    def setUp(self):
        super().setUp()
        from transactions.models import Transaction

        self.Transaction = Transaction
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=1000000)
        self.mark(accounts=[self.bond])
        PotFill.objects.create(category=self.buffer, month=JAN, amount_cents=1000000)

    def reserve(self, month="2027-01"):
        pots = self.client.get(reverse("envelopes"), {"month": month}).json()["pots"]
        return next(p for p in pots if p["category_name"] == "Buffer")["reserve"]

    def test_at_its_goal(self):
        reserve = self.reserve()
        self.assertEqual((reserve["total_cents"], reserve["below_cents"]), (2000000, 0))
        self.assertEqual(reserve["accounts"][0]["value_cents"], 1000000)

    def test_after_a_big_repair(self):
        self.Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 8), amount_cents=-320000, payee="Roofer", category=self.buffer
        )
        reserve = self.reserve()
        self.assertEqual((reserve["total_cents"], reserve["below_cents"]), (1680000, 320000))

    def test_back_at_the_goal(self):
        self.Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 8), amount_cents=-320000, payee="Roofer", category=self.buffer
        )
        PotFill.objects.filter(category=self.buffer, month=JAN).update(amount_cents=1320000)
        self.assertEqual(self.reserve()["below_cents"], 0)

    def test_a_pot_that_isnt_a_reserve(self):
        Category.objects.create(name="Groceries")
        pots = self.client.get(reverse("envelopes"), {"month": "2027-01"}).json()["pots"]
        self.assertIsNone(next(p for p in pots if p["category_name"] == "Groceries")["reserve"])

    def test_the_bond_matures(self):

        self.Transaction.objects.create(
            account=self.savings, date=date(2027, 1, 9), amount_cents=1020000, payee="Bond payout"
        )
        self.client.post(reverse("account-archive", args=[self.bond.id]))
        reserve = self.reserve()
        self.assertEqual((reserve["total_cents"], reserve["accounts"]), (1000000, []))


class FreeMoneyFallingTests(ReserveTestCase):
    """"Free money falling needs attention", on 10 May 2027."""

    def setUp(self):
        super().setUp()
        from transactions.models import Transaction

        self.Transaction = Transaction
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=1600000)
        self.repairs = Category.objects.create(name="Repairs")

    def spend(self, cents, on):
        self.Transaction.objects.create(account=self.crelan, date=on, amount_cents=-cents, payee="x", category=self.repairs)

    def attention(self):
        from .envelopes import envelope_month

        return envelope_month(date(2027, 5, 1), date(2027, 5, 10))["attention"]["free_falling"]

    def test_three_falls_in_a_row(self):
        self.spend(40000, date(2027, 2, 10))
        self.spend(50000, date(2027, 3, 10))
        self.spend(60000, date(2027, 4, 10))
        self.assertEqual(self.attention(), {"amount_cents": 150000, "months": 3})

    def test_one_month_up(self):
        salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)
        self.spend(40000, date(2027, 2, 10))
        self.Transaction.objects.create(
            account=self.crelan, date=date(2027, 3, 1), amount_cents=300000, payee="x", category=salary
        )
        self.spend(60000, date(2027, 4, 10))
        self.assertIsNone(self.attention())

    def test_too_early(self):
        BudgetSettings.objects.update(start_month=date(2027, 3, 1))
        self.spend(50000, date(2027, 3, 10))
        self.spend(60000, date(2027, 4, 10))
        self.assertIsNone(self.attention())

    def test_on_the_overview(self):
        self.spend(40000, date(2027, 2, 10))
        self.spend(50000, date(2027, 3, 10))
        self.spend(60000, date(2027, 4, 10))
        with patch("reports.views._today", lambda: date(2027, 5, 10)):
            body = self.client.get(reverse("report-overview"), {"month": "2027-05"}).json()
        self.assertEqual(body["attention"]["free_falling"]["amount_cents"], 150000)
