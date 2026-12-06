"""Giving categories pots and switching their rules through the API - see
openspec/specs/envelopes ("A pot on a parent or on its subcategories"),
openspec/specs/budgets and openspec/specs/bill-budgets."""

from django.contrib.auth import get_user_model
from households.testing import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from budgets.fixtures import make_limit

from .models import Bill, Category, CategoryLimit, PotFill


class RuleApiTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="rules", password="x"))

    def set_budget(self, category, **body):
        return self.client.put(reverse("category-set-budget", args=[category.id]), body, format="json")


class PotOnParentOrSubcategoriesTests(RuleApiTestCase):
    def setUp(self):
        super().setUp()
        self.food = Category.objects.create(name="Food", budget_kind=Category.BudgetKind.TOP_UP)
        self.restaurant = Category.objects.create(name="Restaurant", parent=self.food)
        self.home = Category.objects.create(name="Home")
        self.energy = Category.objects.create(name="Energy", parent=self.home, budget_kind=Category.BudgetKind.MANUAL)
        self.water = Category.objects.create(name="Water", parent=self.home, budget_kind=Category.BudgetKind.MANUAL)

    def test_a_parent_with_a_pot(self):
        response = self.set_budget(self.restaurant, kind="top_up", amount_cents=10000)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Food holds the pot", response.json()["detail"])

    def test_an_amount_under_a_parent_with_a_pot(self):
        url = reverse("category-set-limit", args=[self.restaurant.id])
        response = self.client.put(url, {"month": None, "limit_cents": 10000}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CategoryLimit.objects.filter(category=self.restaurant).exists())

    def test_subcategories_with_pots(self):
        response = self.set_budget(self.home, kind="manual")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Energy, Water", response.json()["detail"])

    def test_a_pot_cant_move_under_a_parent_with_one(self):
        url = reverse("category-detail", args=[self.energy.id])
        response = self.client.patch(url, {"parent": self.food.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("parent", response.json())

    def test_an_amount_gives_a_category_without_a_pot_top_up_to(self):
        gifts = Category.objects.create(name="Gifts")
        url = reverse("category-set-limit", args=[gifts.id])
        self.assertEqual(self.client.put(url, {"month": None, "limit_cents": 5000}, format="json").status_code, 200)
        gifts.refresh_from_db()
        self.assertEqual(gifts.budget_kind, "top_up")


class RuleSwitchTests(RuleApiTestCase):
    def setUp(self):
        super().setUp()
        self.medical = Category.objects.create(name="Medical")
        make_limit(category=self.medical, month=None, limit_cents=15000)
        PotFill.objects.create(category=self.medical, month="2027-01-01", amount_cents=15000)

    def test_top_up_to_add_each_month(self):
        response = self.set_budget(self.medical, kind="add_monthly")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["budget_kind"], "add_monthly")
        self.assertEqual(response.json()["monthly_limits"]["default_cents"], 15000)
        self.assertTrue(PotFill.objects.filter(category=self.medical).exists())

    def test_monthly_to_yearly_keeps_the_fills(self):
        response = self.set_budget(self.medical, kind="yearly", amount_cents=180000)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CategoryLimit.objects.filter(category=self.medical).exists())
        self.assertEqual(PotFill.objects.get(category=self.medical).amount_cents, 15000)

    def test_monthly_to_bills(self):
        response = self.set_budget(self.medical, kind="bills")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(CategoryLimit.objects.filter(category=self.medical).exists())
        self.assertTrue(PotFill.objects.filter(category=self.medical).exists())

    def test_bills_to_manual_drops_the_bills(self):
        self.set_budget(self.medical, kind="bills")
        Bill.objects.create(category=self.medical, name="GP", day=3, amount_cents=3000, from_month="2027-01-01")
        self.assertEqual(self.set_budget(self.medical, kind="manual").status_code, 200)
        self.assertFalse(Bill.objects.filter(category=self.medical).exists())

    def test_no_monthly_amount_on_a_yearly_pot(self):
        self.set_budget(self.medical, kind="yearly", amount_cents=180000)
        url = reverse("category-set-limit", args=[self.medical.id])
        self.assertEqual(self.client.put(url, {"month": None, "limit_cents": 100}, format="json").status_code, 400)


class SaveUpToTests(RuleApiTestCase):
    def setUp(self):
        super().setUp()
        self.electricity = Category.objects.create(name="Electricity")

    def test_save_up_to_with_a_maximum(self):
        response = self.set_budget(self.electricity, kind="save_up", amount_cents=30000, cap_cents=160000)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            (response.json()["monthly_limits"]["default_cents"], response.json()["monthly_limits"]["cap_cents"]),
            (30000, 160000),
        )

    def test_a_maximum_below_the_amount_is_rejected(self):
        response = self.set_budget(self.electricity, kind="save_up", amount_cents=30000, cap_cents=20000)
        self.assertEqual(response.status_code, 400)
        self.assertIn("cap_cents", response.json())

    def test_a_maximum_is_required(self):
        self.assertEqual(self.set_budget(self.electricity, kind="save_up", amount_cents=30000).status_code, 400)

    def test_switching_away_drops_the_maximum(self):
        self.set_budget(self.electricity, kind="save_up", amount_cents=30000, cap_cents=160000)
        response = self.set_budget(self.electricity, kind="add_monthly")
        self.assertEqual(response.json()["monthly_limits"]["cap_cents"], None)
        self.assertEqual(response.json()["monthly_limits"]["default_cents"], 30000)
