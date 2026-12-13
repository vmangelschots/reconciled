"""Conditions on fill rules - the scenarios of openspec/specs/fill-rules: "A
condition on a reserve", "What a condition proposes", "A condition is checked
at the month before" and "A condition without its reserve"."""

from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from households.testing import TestCase
from transactions.models import Transaction

from budgets.fixtures import make_limit

from .models import BudgetSettings, Category, PotFill

JAN = date(2027, 1, 1)
TODAY = date(2027, 1, 10)
Kind = Category.BudgetKind


@patch("budgets.utils.today", lambda: TODAY)
class ConditionTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="halver", password="x"))
        settings = BudgetSettings.load()
        settings.start_month = JAN
        settings.save()
        self.savings = Account.objects.create(name="Spaarrekening", account_type="savings", starting_balance_cents=0)
        self.buffer = Category.objects.create(
            name="Buffer", budget_kind=Kind.SAVE_UP, is_reserve=True, reserve_goal_cents=1000000
        )
        make_limit(category=self.buffer, limit_cents=50000, cap_cents=1000000)
        self.spending = Category.objects.create(name="Spending money", budget_kind=Kind.TOP_UP)
        make_limit(category=self.spending, limit_cents=40000)

    def set_budget(self, category, **body):
        return self.client.put(reverse("category-set-budget", args=[category.id]), body, format="json")

    def halve(self, category=None, percent=50, **body):
        category = category or self.spending
        body.setdefault("kind", category.budget_kind)
        return self.set_budget(category, condition={"reserve_id": self.buffer.id, "percent": percent}, **body)


class ConditionOnAReserveTests(ConditionTestCase):
    def test_halving_spending_money(self):
        response = self.halve()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            response.json()["condition"], {"reserve_id": self.buffer.id, "reserve_name": "Buffer", "percent": 50}
        )
        self.spending.refresh_from_db()
        self.assertEqual((self.spending.condition_reserve, self.spending.condition_percent), (self.buffer, 50))

    def test_not_on_a_bill(self):
        streaming = Category.objects.create(name="Streaming", budget_kind=Kind.BILLS)
        response = self.halve(streaming)
        self.assertEqual(response.status_code, 400)
        self.assertIn("condition", response.json())
        streaming.refresh_from_db()
        self.assertIsNone(streaming.condition_reserve)

    def test_not_on_itself(self):
        response = self.halve(self.buffer)
        self.assertEqual(response.status_code, 400)
        self.assertIn("own goal", response.json()["condition"])

    def test_only_on_a_reserve(self):
        hobbies = Category.objects.create(name="Hobbies")
        response = self.set_budget(self.spending, kind="top_up", condition={"reserve_id": hobbies.id, "percent": 50})
        self.assertEqual(response.status_code, 400)

    def test_a_percentage_from_0_to_99(self):
        for percent in (-1, 100, 50.5, "50", None):
            with self.subTest(percent=percent):
                self.assertEqual(self.halve(percent=percent).status_code, 400)
        self.assertEqual(self.halve(percent=0).status_code, 200)
        self.assertEqual(self.halve(percent=99).status_code, 200)

    def test_saving_the_rule_without_a_condition_keeps_it(self):
        self.halve()
        response = self.set_budget(self.spending, kind="top_up", amount_cents=45000)
        self.assertEqual(response.json()["condition"]["percent"], 50)

    def test_null_removes_it(self):
        self.halve()
        response = self.set_budget(self.spending, kind="top_up", condition=None)
        self.assertIsNone(response.json()["condition"])

    def test_another_kind_clears_it(self):
        self.halve()
        response = self.set_budget(self.spending, kind="add_monthly")
        self.assertIsNone(response.json()["condition"])

    def test_another_kind_with_a_condition(self):
        self.halve()
        response = self.halve(kind="add_monthly", percent=0)
        self.assertEqual(response.json()["condition"]["percent"], 0)

    def test_removing_the_rule_clears_it(self):
        self.halve()
        self.client.delete(reverse("category-set-budget", args=[self.spending.id]))
        self.spending.refresh_from_db()
        self.assertIsNone(self.spending.condition_reserve)
        self.assertIsNone(self.spending.condition_percent)


class ConditionWithoutItsReserveTests(ConditionTestCase):
    def setUp(self):
        super().setUp()
        self.halve()
        PotFill.objects.create(category=self.spending, month=JAN, amount_cents=20000)

    def dependents(self):
        return self.client.get(reverse("category-reserve", args=[self.buffer.id])).json()["dependents"]

    def test_the_reserve_lists_its_dependents(self):
        hobbies = Category.objects.create(name="Hobbies", budget_kind=Kind.ADD_MONTHLY)
        make_limit(category=hobbies, limit_cents=10000)
        self.halve(hobbies, percent=0)
        self.assertEqual(
            [d["category_name"] for d in self.dependents()], ["Hobbies", "Spending money"]
        )

    def test_buffer_is_unmarked(self):
        url = reverse("category-detail", args=[self.buffer.id])
        response = self.client.patch(url, {"is_reserve": False}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.spending.refresh_from_db()
        self.assertIsNone(self.spending.condition_reserve)
        self.assertIsNone(self.spending.condition_percent)
        # Its earlier fills stay.
        self.assertTrue(PotFill.objects.filter(category=self.spending, amount_cents=20000).exists())
        self.assertEqual(self.dependents(), [])

    def test_buffer_is_deleted(self):
        response = self.client.delete(reverse("category-detail", args=[self.buffer.id]))
        self.assertEqual(response.status_code, 204, response.content)
        self.spending.refresh_from_db()
        self.assertIsNone(self.spending.condition_reserve)
        self.assertIsNone(self.spending.condition_percent)
