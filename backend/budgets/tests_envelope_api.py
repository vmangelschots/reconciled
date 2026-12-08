"""The envelope API: fills, Autofill, Fill all, Undo and Move - the scenarios
of openspec/specs/envelopes and openspec/specs/fill-rules."""

from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from households.testing import TestCase
from transactions.models import Transaction

from budgets.fixtures import make_limit

from .models import BudgetSettings, Category, PotFill, YearlyBudget

JAN = date(2027, 1, 1)
TODAY = date(2027, 1, 10)


def fill(category, month):
    row = PotFill.objects.filter(category=category, month=month).first()
    return row.amount_cents if row else 0


@patch("budgets.utils.today", lambda: TODAY)
class EnvelopeApiTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="filler", password="x"))
        settings = BudgetSettings.load()
        settings.start_month = JAN
        settings.save()
        self.crelan = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=100000)
        self.groceries = Category.objects.create(name="Groceries")
        make_limit(category=self.groceries, limit_cents=80000)
        self.medical = Category.objects.create(name="Medical")
        make_limit(category=self.medical, limit_cents=15000)
        Category.objects.filter(pk=self.medical.pk).update(budget_kind=Category.BudgetKind.ADD_MONTHLY)

    def put_fill(self, category, month, cents):
        return self.client.put(reverse("fill", args=[category.id, month]), {"amount_cents": cents}, format="json")

    def post(self, name, body):
        return self.client.post(reverse(name), body, format="json")


class FillTests(EnvelopeApiTestCase):
    def test_the_month(self):
        response = self.client.get(reverse("envelopes"), {"month": "2027-01"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["month"], "2027-01")
        self.assertEqual(response.json()["headline"]["to_assign_cents"], 100000)

    def test_typing_a_fill(self):
        response = self.put_fill(self.medical, "2027-01", 15000)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["headline"]["to_assign_cents"], 85000)
        self.assertEqual(fill(self.medical, JAN), 15000)

    def test_lowering_a_fill(self):
        self.put_fill(self.medical, "2027-01", 15000)
        response = self.put_fill(self.medical, "2027-01", 10000)
        self.assertEqual(response.json()["headline"]["to_assign_cents"], 90000)

    def test_zero_removes_the_row(self):
        self.put_fill(self.medical, "2027-01", 15000)
        self.put_fill(self.medical, "2027-01", 0)
        self.assertFalse(PotFill.objects.exists())

    def test_below_zero_is_allowed(self):
        self.assertEqual(self.put_fill(self.medical, "2027-01", -5000).status_code, 200)

    def test_before_the_start(self):
        response = self.put_fill(self.medical, "2026-12", 15000)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PotFill.objects.exists())

    def test_a_category_without_a_pot(self):
        salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)
        self.assertEqual(self.put_fill(salary, "2027-01", 1000).status_code, 400)
        food = Category.objects.create(name="Food", covers_subcategories=True)
        takeout = Category.objects.create(name="Takeout", parent=food)
        response = self.put_fill(takeout, "2027-01", 1000)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Food", response.json()["detail"])

    def test_a_pot_without_a_rule_is_filled(self):
        gifts = Category.objects.create(name="Gifts")
        self.assertEqual(self.put_fill(gifts, "2027-01", 1000).status_code, 200)

    def test_not_started(self):
        BudgetSettings.objects.update(start_month=None)
        self.assertEqual(self.put_fill(self.medical, "2027-01", 1000).status_code, 400)
        self.assertFalse(self.client.get(reverse("envelopes"), {"month": "2027-01"}).json()["started"])


class AutofillTests(EnvelopeApiTestCase):
    def setUp(self):
        super().setUp()
        PotFill.objects.create(category=self.groceries, month=JAN, amount_cents=80000)
        Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 14), amount_cents=-61200, payee="Delhaize", category=self.groceries
        )

    def autofill(self, category, month="2027-02"):
        return self.client.post(reverse("fill-autofill", args=[category.id, month]))

    def test_autofill_groceries(self):
        response = self.autofill(self.groceries)
        self.assertEqual(response.json()["amount_cents"], 61200)
        self.assertEqual(fill(self.groceries, date(2027, 2, 1)), 61200)

    def test_autofill_again_changes_nothing(self):
        self.autofill(self.groceries)
        self.autofill(self.groceries)
        self.assertEqual(fill(self.groceries, date(2027, 2, 1)), 61200)

    def test_a_pot_for_a_project(self):
        garden = Category.objects.create(name="Garden", budget_kind=Category.BudgetKind.MANUAL)
        self.assertEqual(self.autofill(garden).status_code, 400)

    def test_autofill_a_pot_without_a_rule(self):
        gifts = Category.objects.create(name="Gifts")
        Transaction.objects.create(account=self.crelan, date=date(2027, 1, 20), amount_cents=-3500, payee="x", category=gifts)
        response = self.autofill(gifts)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(fill(gifts, date(2027, 2, 1)), 3500)


class FillAllTests(EnvelopeApiTestCase):
    def setUp(self):
        super().setUp()
        self.garden = Category.objects.create(name="Garden", budget_kind=Category.BudgetKind.MANUAL)
        PotFill.objects.create(category=self.garden, month=JAN, amount_cents=5000)

    def test_filling_january(self):
        response = self.post("fill-all", {"month": "2027-01"})
        self.assertEqual(response.json()["filled_cents"], 95000)
        # Money 1,000; pots 800 + 150 + 50.
        self.assertEqual(response.json()["headline"]["to_assign_cents"], 100000 - 100000)

    def test_it_fills_below_zero(self):
        Account.objects.filter(pk=self.crelan.pk).update(starting_balance_cents=10000)
        response = self.post("fill-all", {"month": "2027-01"})
        self.assertEqual(response.json()["headline"]["to_assign_cents"], 10000 - 100000)

    def test_a_pot_filled_more_by_hand(self):
        PotFill.objects.create(category=self.medical, month=JAN, amount_cents=20000)
        changed = self.post("fill-all", {"month": "2027-01"}).json()["changed"]
        self.assertEqual(fill(self.medical, JAN), 20000)
        self.assertEqual([c["category_id"] for c in changed], [self.groceries.id])

    def test_a_pot_for_a_project(self):
        self.post("fill-all", {"month": "2027-01"})
        self.assertEqual(fill(self.garden, JAN), 5000)

    def test_pots_without_a_rule(self):
        gifts = Category.objects.create(name="Gifts")
        Transaction.objects.create(account=self.crelan, date=date(2027, 1, 5), amount_cents=-3500, payee="x", category=gifts)
        Transaction.objects.create(account=self.crelan, date=date(2027, 1, 5), amount_cents=-3000, payee="x", category=self.garden)
        self.post("fill-all", {"month": "2027-01"})
        self.assertEqual((fill(gifts, JAN), fill(self.garden, JAN)), (3500, 5000))

    def test_booked_on_the_parent(self):
        home = Category.objects.create(name="Home")
        Category.objects.create(name="Energy", parent=home)
        Transaction.objects.create(account=self.crelan, date=date(2027, 1, 5), amount_cents=-2500, payee="x", category=home)
        pots = {p["category_name"]: p for p in self.client.get(reverse("envelopes"), {"month": "2027-01"}).json()["pots"]}
        self.assertTrue(pots["Home"]["groups"])
        self.assertEqual((pots["Home"]["available_cents"], pots["Home"]["kind"]), (-2500, "manual"))

    def test_undo(self):
        PotFill.objects.create(category=self.medical, month=JAN, amount_cents=1000)
        changed = self.post("fill-all", {"month": "2027-01"}).json()["changed"]
        undo = [{"category_id": c["category_id"], "month": c["month"], "amount_cents": c["before_cents"]} for c in changed]
        response = self.client.put(reverse("fill-batch"), {"month": "2027-01", "fills": undo}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual((fill(self.groceries, JAN), fill(self.medical, JAN)), (0, 1000))

    def test_a_batch_is_all_or_nothing(self):
        lines = [
            {"category_id": self.groceries.id, "month": "2027-01", "amount_cents": 100},
            {"category_id": self.groceries.id, "month": "2026-12", "amount_cents": 100},
        ]
        response = self.client.put(reverse("fill-batch"), {"month": "2027-01", "fills": lines}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(PotFill.objects.filter(category=self.groceries).exists())


@patch("budgets.utils.today", lambda: date(2027, 7, 10))
class MoveTests(EnvelopeApiTestCase):
    def setUp(self):
        super().setUp()
        self.clothing = Category.objects.create(name="Clothing (Angela)", budget_kind=Category.BudgetKind.YEARLY)
        YearlyBudget.objects.create(category=self.clothing, from_year=2027, amount_cents=120000)
        for month in range(1, 7):
            PotFill.objects.create(category=self.clothing, month=date(2027, month, 1), amount_cents=10000)
        PotFill.objects.create(category=self.clothing, month=date(2027, 7, 1), amount_cents=25000)
        self.car = Category.objects.create(name="Car", budget_kind=Category.BudgetKind.MANUAL)

    def move(self, source, destination, cents, lower=False):
        return self.post(
            "fill-move",
            {"month": "2027-07", "from": source.id, "to": destination.id if destination else None,
             "amount_cents": cents, "lower_yearly": lower},
        )

    def test_from_clothing_to_car(self):
        before = self.client.get(reverse("envelopes"), {"month": "2027-07"}).json()["headline"]["to_assign_cents"]
        response = self.move(self.clothing, self.car, 20000)
        self.assertEqual(response.status_code, 200)
        self.assertEqual((fill(self.clothing, date(2027, 7, 1)), fill(self.car, date(2027, 7, 1))), (5000, 20000))
        self.assertEqual(response.json()["headline"]["to_assign_cents"], before)

    def test_back_to_to_assign(self):
        before = self.client.get(reverse("envelopes"), {"month": "2027-07"}).json()["headline"]["to_assign_cents"]
        response = self.move(self.clothing, None, 5000)
        self.assertEqual(response.json()["headline"]["to_assign_cents"], before + 5000)

    def test_catching_up_later(self):
        PotFill.objects.filter(category=self.clothing, month=date(2027, 7, 1)).delete()
        PotFill.objects.filter(category=self.clothing, month=date(2027, 6, 1)).update(amount_cents=-10000)
        # 600 filled by June, 200 of it moved out in June.
        response = self.client.post(reverse("fill-autofill", args=[self.clothing.id, "2027-07"]))
        self.assertEqual(response.json()["amount_cents"], 13334)
        self.assertEqual(YearlyBudget.objects.get(category=self.clothing).amount_cents, 120000)

    def test_lowering_the_budget(self):
        self.move(self.clothing, self.car, 20000, lower=True)
        self.assertEqual(YearlyBudget.objects.get(category=self.clothing, from_year=2027).amount_cents, 100000)

    def test_not_for_top_up_to(self):
        PotFill.objects.create(category=self.groceries, month=date(2027, 7, 1), amount_cents=80000)
        response = self.move(self.groceries, self.car, 10000, lower=True)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(fill(self.groceries, date(2027, 7, 1)), 80000)

    def test_a_move_needs_an_amount(self):
        self.assertEqual(self.move(self.clothing, self.car, 0).status_code, 400)


@patch("budgets.utils.today", lambda: date(2026, 12, 6))
class SwitchOverTests(EnvelopeApiTestCase):
    def setUp(self):
        super().setUp()
        Category.objects.filter(pk=self.medical.pk).update(budget_kind=Category.BudgetKind.TOP_UP)
        BudgetSettings.objects.update(
            start_month=None,
            removed_caps=[{"category_id": 9, "name": "Restaurant", "parent_name": "Food", "held": "€100.00 a month"}],
        )

    def switch(self, **body):
        return self.post("switch-over", body)

    def test_the_switch_over_asks_about_monthly_budgets(self):
        response = self.client.get(reverse("budget-settings")).json()
        self.assertIsNone(response["start_month"])
        self.assertEqual(
            [(m["category_name"], m["amount_cents"], m["kind"]) for m in response["monthly"]],
            [("Groceries", 80000, "top_up"), ("Medical", 15000, "top_up")],
        )
        # To assign starts with all the Everyday and Savings money.
        self.assertIsInstance(response["budget_money_cents"], int)

    def test_switching_in_december(self):
        response = self.switch(start_month="2027-01", kinds={str(self.medical.id): "add_monthly"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["start_month"], "2027-01")
        self.medical.refresh_from_db()
        self.groceries.refresh_from_db()
        self.assertEqual((self.groceries.budget_kind, self.medical.budget_kind), ("top_up", "add_monthly"))
        self.assertFalse(PotFill.objects.exists())

    def test_a_cap_is_removed(self):
        removed = self.client.get(reverse("budget-settings")).json()["removed_caps"]
        self.assertEqual([(c["name"], c["parent_name"]) for c in removed], [("Restaurant", "Food")])

    def test_income_is_suggested(self):
        salary = Category.objects.create(name="Salary")
        benefit = Category.objects.create(name="Child benefit")
        gifts = Category.objects.create(name="Gifts")
        for category, cents in ((salary, 420000), (benefit, 18000), (gifts, -3500)):
            Transaction.objects.create(account=self.crelan, date=date(2026, 6, 25), amount_cents=cents, payee="x", category=category)
        suggested = self.client.get(reverse("budget-settings"), {"start_month": "2027-01"}).json()["income_suggestions"]
        self.assertEqual([s["category_name"] for s in suggested], ["Child benefit", "Salary"])
        response = self.switch(start_month="2027-01", income=[salary.id, benefit.id])
        self.assertEqual(response.status_code, 200)
        kinds = dict(Category.objects.values_list("name", "budget_kind"))
        self.assertEqual((kinds["Salary"], kinds["Child benefit"], kinds["Gifts"]), ("income", "income", "manual"))

    def test_only_once(self):
        self.switch(start_month="2027-01")
        self.assertEqual(self.switch(start_month="2027-02").status_code, 400)

    def test_another_kind_is_rejected(self):
        response = self.switch(start_month="2027-01", kinds={str(self.medical.id): "yearly"})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(BudgetSettings.load().start_month)


class StartMonthTests(EnvelopeApiTestCase):
    def put_start(self, **body):
        return self.client.put(reverse("budget-settings"), body, format="json")

    def test_moving_the_start_later(self):
        PotFill.objects.create(category=self.groceries, month=JAN, amount_cents=80000)
        PotFill.objects.create(category=self.groceries, month=date(2027, 2, 1), amount_cents=1000)
        response = self.put_start(start_month="2027-02")
        self.assertEqual(response.status_code, 400)
        self.assertEqual([f["month"] for f in response.json()["fills_removed"]], ["2027-01"])
        self.assertEqual(BudgetSettings.load().start_month, JAN)
        self.assertEqual(self.put_start(start_month="2027-02", confirm=True).status_code, 200)
        self.assertEqual(list(PotFill.objects.values_list("month", flat=True)), [date(2027, 2, 1)])
        self.assertEqual(BudgetSettings.load().start_month, date(2027, 2, 1))

    def test_moving_it_earlier(self):
        self.assertEqual(self.put_start(start_month="2026-11").json()["start_month"], "2026-11")

    def test_no_clearing(self):
        self.assertEqual(self.put_start(start_month=None).status_code, 400)
        self.assertEqual(BudgetSettings.load().start_month, JAN)


class RemovePotTests(EnvelopeApiTestCase):
    def setUp(self):
        super().setUp()
        PotFill.objects.create(category=self.groceries, month=JAN, amount_cents=40000)
        make_limit(category=self.groceries, month=date(2027, 12, 1), limit_cents=60000)
        Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 5), amount_cents=-28000, payee="x", category=self.groceries
        )

    def url(self, category):
        return reverse("category-set-budget", args=[category.id])

    def to_assign(self):
        return self.client.get(reverse("envelopes"), {"month": "2027-01"}).json()["headline"]["to_assign_cents"]

    def test_confirm_the_removal(self):
        self.assertEqual(
            self.client.get(self.url(self.groceries)).json(),
            {"fill_count": 1, "override_count": 1, "year_count": 0, "bill_count": 0, "balance_cents": 12000},
        )
        self.assertTrue(PotFill.objects.filter(category=self.groceries).exists())

    def test_remove_a_monthly_budget(self):
        before = self.to_assign()
        self.assertEqual(self.client.delete(self.url(self.groceries)).status_code, 200)
        self.groceries.refresh_from_db()
        self.assertEqual(self.groceries.budget_kind, "manual")
        self.assertTrue(PotFill.objects.filter(category=self.groceries).exists())
        self.assertEqual(self.to_assign(), before)

    def test_a_negative_pot(self):
        Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 6), amount_cents=-24000, payee="x", category=self.groceries
        )
        self.assertEqual(self.client.get(self.url(self.groceries)).json()["balance_cents"], -12000)

    def test_nothing_to_list(self):
        streaming = Category.objects.create(name="Streaming", budget_kind=Category.BudgetKind.BILLS)
        self.assertEqual(
            self.client.get(self.url(streaming)).json(),
            {"fill_count": 0, "override_count": 0, "year_count": 0, "bill_count": 0, "balance_cents": 0},
        )

    def test_a_parent_becomes_a_group(self):
        restaurant = Category.objects.create(name="Restaurant", parent=self.groceries)
        self.client.delete(self.url(self.groceries))
        response = self.client.put(self.url(restaurant), {"kind": "manual"}, format="json")
        self.assertEqual(response.status_code, 200)

    @patch("budgets.utils.today", lambda: date(2027, 12, 3))
    def test_back_to_the_default(self):
        url = reverse("category-set-limit", args=[self.groceries.id])
        self.assertEqual(self.client.delete(f"{url}?month=2027-12").status_code, 200)
        month = self.client.get(reverse("envelopes"), {"month": "2027-12"}).json()
        groceries = next(p for p in month["pots"] if p["category_name"] == "Groceries")
        self.assertEqual(groceries["rule"]["amount_cents"], 80000)
