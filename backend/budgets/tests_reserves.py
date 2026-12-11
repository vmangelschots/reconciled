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
