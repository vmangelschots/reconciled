"""Buffer pots and saving marks on categories - the scenarios "Buffer pots",
"A buffer below its goal" and "Buffer money" of openspec/specs/envelopes, and
"Marking a category as saving" of openspec/specs/budget-overview. Buffers are
stored as `is_reserve`."""

from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from households.testing import TestCase

from budgets.fixtures import make_limit

from .models import BudgetSettings, Category, PotFill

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
        self.buffer = Category.objects.create(name="Emergency budget", budget_kind=Category.BudgetKind.SAVE_UP)
        make_limit(category=self.buffer, limit_cents=50000, cap_cents=1000000)

    def patch_category(self, category, body):
        return self.client.patch(reverse("category-detail", args=[category.id]), body, format="json")

    def mark(self, category=None):
        return self.patch_category(category or self.buffer, {"is_reserve": True})

    def set_budget(self, category, **body):
        return self.client.put(reverse("category-set-budget", args=[category.id]), body, format="json")


class BufferPotTests(ReserveTestCase):
    def test_the_households_emergency_budget(self):
        response = self.mark()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["is_reserve"])
        self.buffer.refresh_from_db()
        # It keeps its rule.
        self.assertEqual(self.buffer.budget_kind, Category.BudgetKind.SAVE_UP)

    def test_top_up_to_can_be_a_buffer(self):
        car = Category.objects.create(name="Car fund")
        make_limit(category=car, limit_cents=300000)
        self.assertEqual(self.mark(car).status_code, 200)

    def test_a_pot_without_a_maximum(self):
        for kind in ("manual", "add_monthly", "yearly"):
            with self.subTest(kind=kind):
                gifts = Category.objects.create(name=f"Gifts {kind}", budget_kind=kind)
                response = self.mark(gifts)
                self.assertEqual(response.status_code, 400)
                self.assertIn("saves up to a goal", response.json()["is_reserve"][0])

    def test_switching_a_buffers_rule(self):
        self.mark()
        for kind in ("add_monthly", "yearly", "manual", "income"):
            with self.subTest(kind=kind):
                response = self.set_budget(self.buffer, kind=kind, amount_cents=10000)
                self.assertEqual(response.status_code, 400)
                self.assertIn("Unmark it as a buffer first", response.json()["detail"])
        self.assertEqual(self.client.delete(reverse("category-set-budget", args=[self.buffer.id])).status_code, 400)
        self.buffer.refresh_from_db()
        self.assertEqual(self.buffer.budget_kind, Category.BudgetKind.SAVE_UP)

    def test_between_save_up_to_and_top_up_to(self):
        self.mark()
        self.assertEqual(self.set_budget(self.buffer, kind="top_up").status_code, 200)
        self.buffer.refresh_from_db()
        self.assertTrue(self.buffer.is_reserve)

    def test_unmarking_keeps_rule_fills_and_balance(self):
        self.mark()
        PotFill.objects.create(category=self.buffer, month=JAN, amount_cents=50000)
        response = self.patch_category(self.buffer, {"is_reserve": False})
        self.assertEqual(response.status_code, 200)
        self.buffer.refresh_from_db()
        self.assertFalse(self.buffer.is_reserve)
        self.assertEqual(self.buffer.budget_kind, Category.BudgetKind.SAVE_UP)
        self.assertTrue(PotFill.objects.filter(category=self.buffer).exists())

    def test_income_cant_be_a_buffer(self):
        salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)
        response = self.mark(salary)
        self.assertEqual(response.status_code, 400)
        self.assertIn("is_reserve", response.json())

    def test_a_covered_subcategory_cant_be_a_buffer(self):
        household = Category.objects.create(name="Household", covers_subcategories=True)
        cleaning = Category.objects.create(name="Cleaning", parent=household)
        response = self.mark(cleaning)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Household", response.json()["is_reserve"][0])

    def test_a_plan_switching_its_rule_unmarks_it(self):
        self.mark()
        self.buffer.refresh_from_db()
        self.buffer.budget_kind = Category.BudgetKind.YEARLY
        self.buffer.save(update_fields=["budget_kind"])
        self.buffer.refresh_from_db()
        self.assertFalse(self.buffer.is_reserve)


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
        Category.objects.filter(pk=self.buffer.pk).update(is_reserve=True)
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


class BufferBelowGoalTests(ReserveTestCase):
    def setUp(self):
        super().setUp()
        from transactions.models import Transaction

        self.Transaction = Transaction
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=1000000)
        self.mark()
        PotFill.objects.create(category=self.buffer, month=JAN, amount_cents=1000000)

    def reserve(self, month="2027-01"):
        pots = self.client.get(reverse("envelopes"), {"month": month}).json()["pots"]
        return next(p for p in pots if p["category_name"] == "Emergency budget")["reserve"]

    def repair(self):
        self.Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 8), amount_cents=-320000, payee="Roofer", category=self.buffer
        )

    def test_at_its_goal(self):
        self.assertEqual(self.reserve(), {"goal_cents": 1000000, "total_cents": 1000000, "below_cents": 0})

    def test_after_a_big_repair(self):
        self.repair()
        reserve = self.reserve()
        self.assertEqual((reserve["total_cents"], reserve["below_cents"]), (680000, 320000))

    def test_back_at_the_goal(self):
        self.repair()
        PotFill.objects.filter(category=self.buffer, month=JAN).update(amount_cents=1320000)
        self.assertEqual(self.reserve()["below_cents"], 0)

    def test_the_goal_follows_the_rule(self):
        make_limit(category=self.buffer, limit_cents=50000, cap_cents=1500000, from_month=date(2027, 2, 1))
        self.assertEqual(self.reserve()["goal_cents"], 1000000)
        self.assertEqual(self.reserve("2027-02")["goal_cents"], 1500000)

    def test_top_up_to_a_months_own_amount(self):
        car = Category.objects.create(name="Car fund")
        make_limit(category=car, limit_cents=300000)
        make_limit(category=car, month=JAN, limit_cents=400000)
        self.mark(car)
        pots = self.client.get(reverse("envelopes"), {"month": "2027-01"}).json()["pots"]
        self.assertEqual(next(p for p in pots if p["category_name"] == "Car fund")["reserve"]["goal_cents"], 400000)

    def test_a_pot_that_isnt_a_buffer(self):
        Category.objects.create(name="Groceries")
        pots = self.client.get(reverse("envelopes"), {"month": "2027-01"}).json()["pots"]
        self.assertIsNone(next(p for p in pots if p["category_name"] == "Groceries")["reserve"])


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
