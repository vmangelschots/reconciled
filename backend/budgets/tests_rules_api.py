"""Giving categories pots and switching their rules through the API - see
openspec/specs/envelopes ("A rule on a parent or on its subcategories", "Income categories", "Make one pot or split it"),
openspec/specs/budgets and openspec/specs/bill-budgets."""

from django.contrib.auth import get_user_model
from households.testing import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from budgets.fixtures import make_limit

from datetime import date

from accounts.models import Account
from transactions.models import Transaction

from .models import Bill, BudgetSettings, Category, CategoryLimit, PotFill


class RuleApiTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="rules", password="x"))

    def set_budget(self, category, **body):
        return self.client.put(reverse("category-set-budget", args=[category.id]), body, format="json")


class RuleOnParentOrSubcategoriesTests(RuleApiTestCase):
    def setUp(self):
        super().setUp()
        self.food = Category.objects.create(name="Food", budget_kind=Category.BudgetKind.TOP_UP, covers_subcategories=True)
        self.restaurant = Category.objects.create(name="Restaurant", parent=self.food)
        self.home = Category.objects.create(name="Home")
        self.energy = Category.objects.create(name="Energy", parent=self.home, budget_kind=Category.BudgetKind.TOP_UP)
        self.water = Category.objects.create(name="Water", parent=self.home, budget_kind=Category.BudgetKind.TOP_UP)

    def test_a_parent_with_a_rule(self):
        response = self.set_budget(self.restaurant, kind="top_up", amount_cents=10000)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Food holds the rule", response.json()["detail"])

    def test_an_amount_under_a_covering_parent(self):
        url = reverse("category-set-limit", args=[self.restaurant.id])
        response = self.client.put(url, {"month": None, "limit_cents": 10000}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CategoryLimit.objects.filter(category=self.restaurant).exists())

    def test_subcategories_with_rules(self):
        response = self.set_budget(self.home, kind="top_up", amount_cents=10000)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Energy, Water", response.json()["detail"])

    def test_a_rule_cant_move_under_a_covering_parent(self):
        url = reverse("category-detail", args=[self.energy.id])
        response = self.client.patch(url, {"parent": self.food.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("parent", response.json())

    def test_an_amount_gives_a_pot_without_a_rule_top_up_to(self):
        gifts = Category.objects.create(name="Gifts")
        url = reverse("category-set-limit", args=[gifts.id])
        self.assertEqual(self.client.put(url, {"month": None, "limit_cents": 5000}, format="json").status_code, 200)
        gifts.refresh_from_db()
        self.assertEqual(gifts.budget_kind, "top_up")

    def test_a_parent_getting_a_rule_covers_and_takes_the_fills(self):
        car = Category.objects.create(name="Car")
        fuel = Category.objects.create(name="Fuel", parent=car)
        PotFill.objects.create(category=fuel, month="2027-01-01", amount_cents=20000)
        self.assertEqual(self.set_budget(car, kind="top_up", amount_cents=30000).status_code, 200)
        car.refresh_from_db()
        self.assertTrue(car.covers_subcategories)
        self.assertEqual(PotFill.objects.get(category=car).amount_cents, 20000)
        self.assertFalse(PotFill.objects.filter(category=fuel).exists())

    def test_the_rule_goes_the_pot_stays(self):
        PotFill.objects.create(category=self.food, month="2027-01-01", amount_cents=50000)
        self.assertEqual(self.client.delete(reverse("category-set-budget", args=[self.food.id])).status_code, 200)
        self.food.refresh_from_db()
        self.assertEqual((self.food.budget_kind, self.food.covers_subcategories), ("manual", True))
        self.assertEqual(PotFill.objects.get(category=self.food).amount_cents, 50000)


class IncomeTests(RuleApiTestCase):
    def setUp(self):
        super().setUp()
        self.salary = Category.objects.create(name="Salary")
        self.bonus = Category.objects.create(name="Bonus", parent=self.salary)
        PotFill.objects.create(category=self.salary, month="2027-01-01", amount_cents=10000)

    def test_making_salary_income(self):
        removal = self.client.get(reverse("category-set-budget", args=[self.salary.id])).json()
        self.assertEqual(removal["fill_count"], 1)
        response = self.set_budget(self.salary, kind="income")
        self.assertEqual(response.status_code, 200)
        self.bonus.refresh_from_db()
        self.assertEqual((response.json()["budget_kind"], self.bonus.budget_kind), ("income", "income"))
        self.assertFalse(PotFill.objects.exists())

    def test_not_under_a_covering_parent(self):
        food = Category.objects.create(name="Food", budget_kind="top_up", covers_subcategories=True)
        refunds = Category.objects.create(name="Refunds", parent=food)
        self.assertEqual(self.set_budget(refunds, kind="income").status_code, 400)

    def test_no_rule_on_a_subcategory_of_income(self):
        self.set_budget(self.salary, kind="income")
        self.assertEqual(self.set_budget(self.bonus, kind="top_up", amount_cents=100).status_code, 400)

    def test_moving_under_income_makes_it_income(self):
        self.set_budget(self.salary, kind="income")
        gifts = Category.objects.create(name="Gifts received")
        self.client.patch(reverse("category-detail", args=[gifts.id]), {"parent": self.salary.id}, format="json")
        gifts.refresh_from_db()
        self.assertEqual(gifts.budget_kind, "income")


class CombineAndSplitTests(RuleApiTestCase):
    def setUp(self):
        super().setUp()
        BudgetSettings.objects.update_or_create(defaults={"start_month": date(2027, 1, 1)})
        self.car = Category.objects.create(name="Car")
        self.fuel = Category.objects.create(name="Fuel", parent=self.car)
        self.maintenance = Category.objects.create(name="Maintenance", parent=self.car)
        PotFill.objects.create(category=self.fuel, month="2027-01-01", amount_cents=20000)
        PotFill.objects.create(category=self.maintenance, month="2027-01-01", amount_cents=5000)

    def test_making_one_pot(self):
        self.assertEqual(self.client.post(reverse("category-combine", args=[self.car.id])).status_code, 200)
        self.car.refresh_from_db()
        self.assertTrue(self.car.covers_subcategories)
        self.assertEqual(list(PotFill.objects.values_list("category__name", "amount_cents")), [("Car", 25000)])

    def test_not_while_a_subcategory_has_a_rule(self):
        self.client.put(reverse("category-set-budget", args=[self.fuel.id]), {"kind": "top_up", "amount_cents": 100}, format="json")
        response = self.client.post(reverse("category-combine", args=[self.car.id]))
        self.assertEqual(response.status_code, 400)
        self.assertIn("Fuel", response.json()["detail"])

    def test_splitting(self):
        self.client.post(reverse("category-combine", args=[self.car.id]))
        account = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=0)
        Transaction.objects.create(account=account, date=date(2027, 1, 9), amount_cents=-18000, payee="x", category=self.fuel)
        preview = self.client.get(reverse("category-split", args=[self.car.id])).json()["pots"]
        self.assertEqual(
            [(p["category_name"], p["balance_cents"]) for p in preview],
            [("Car", 25000), ("Fuel", -18000), ("Maintenance", 0)],
        )
        self.assertEqual(self.client.post(reverse("category-split", args=[self.car.id])).status_code, 200)
        self.car.refresh_from_db()
        self.assertFalse(self.car.covers_subcategories)

    def test_no_split_while_the_parent_has_a_rule(self):
        self.client.put(reverse("category-set-budget", args=[self.car.id]), {"kind": "top_up", "amount_cents": 100}, format="json")
        self.assertEqual(self.client.post(reverse("category-split", args=[self.car.id])).status_code, 400)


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
