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

from .models import BudgetSettings, Category, CategoryLimit, PotFill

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
        self.buffer = Category.objects.create(name="Buffer", budget_kind=Kind.SAVE_UP, is_reserve=True)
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


class ConditionProposalTestCase(ConditionTestCase):
    """Proposals per month, with the condition on Spending money at 50%."""

    def setUp(self):
        super().setUp()
        self.spending.condition_reserve, self.spending.condition_percent = self.buffer, 50
        self.spending.save()

    def fill(self, category, month, cents):
        PotFill.objects.create(category=category, month=month, amount_cents=cents)

    def spend(self, category, day, cents):
        Transaction.objects.create(account=self.savings, date=day, amount_cents=-cents, payee="x", category=category)

    def pot(self, category, month):
        from .envelopes import pot_months

        return pot_months(month, JAN)[category.id]

    def proposal(self, category, month):
        return self.pot(category, month).proposal_cents


class WhatAConditionProposesTests(ConditionProposalTestCase):
    FEB = date(2027, 2, 1)

    def test_top_up_to_at_half(self):
        self.fill(self.spending, JAN, 5000)
        pot = self.pot(self.spending, self.FEB)
        self.assertEqual(pot.proposal_cents, 15000)
        self.assertEqual((pot.rule.reduced_percent, pot.rule.reserve_id), (50, self.buffer.id))

    def test_add_each_month_paused(self):
        hobbies = Category.objects.create(
            name="Hobbies", budget_kind=Kind.ADD_MONTHLY, condition_reserve=self.buffer, condition_percent=0
        )
        make_limit(category=hobbies, limit_cents=10000)
        self.assertEqual(self.proposal(hobbies, self.FEB), 0)

    def test_save_up_to_keeps_its_maximum(self):
        holiday = Category.objects.create(
            name="Holiday", budget_kind=Kind.SAVE_UP, condition_reserve=self.buffer, condition_percent=50
        )
        make_limit(category=holiday, limit_cents=30000, cap_cents=200000)
        self.fill(holiday, JAN, 190000)
        self.assertEqual(self.proposal(holiday, self.FEB), 10000)
        # Further from its maximum it saves half its amount a month.
        PotFill.objects.filter(category=holiday).update(amount_cents=100000)
        self.assertEqual(self.proposal(holiday, self.FEB), 15000)

    def test_a_december_amount(self):
        make_limit(category=self.spending, month=date(2027, 12, 1), limit_cents=60000)
        self.assertEqual(self.proposal(self.spending, date(2027, 12, 1)), 30000)

    def test_rounds_up_to_the_cent(self):
        self.spending.condition_percent = 33
        self.spending.save()
        CategoryLimit.objects.filter(category=self.spending).update(limit_cents=10001)
        # 33% of 100.01 is 33.0033, rounded up.
        self.assertEqual(self.proposal(self.spending, self.FEB), 3301)

    def test_the_reserve_is_full(self):
        self.fill(self.buffer, JAN, 1000000)
        pot = self.pot(self.spending, self.FEB)
        self.assertEqual(pot.proposal_cents, 40000)
        self.assertIsNone(pot.rule.reduced_percent)

    def test_the_start_month_uses_the_day_before(self):
        # Pots hold nothing before the start month, so Buffer is below its goal.
        self.assertEqual(self.proposal(self.spending, JAN), 20000)


class ConditionCheckedAtTheMonthBeforeTests(ConditionProposalTestCase):
    MAR, APR = date(2027, 3, 1), date(2027, 4, 1)

    def setUp(self):
        super().setUp()
        self.fill(self.buffer, JAN, 1000000)

    def test_buffer_drops_in_march(self):
        self.spend(self.buffer, date(2027, 3, 2), 320000)
        self.assertEqual(self.proposal(self.spending, self.MAR), 40000)
        self.assertEqual(self.proposal(self.spending, self.APR), 20000)
        self.assertEqual(self.proposal(self.spending, date(2027, 5, 1)), 20000)

    def test_filled_back_up(self):
        self.spend(self.buffer, date(2027, 3, 2), 320000)
        self.fill(self.buffer, date(2027, 6, 1), 320000)
        self.assertEqual(self.proposal(self.spending, date(2027, 6, 1)), 20000)
        self.assertEqual(self.proposal(self.spending, date(2027, 7, 1)), 40000)


class ConditionInTheEnvelopesTests(ConditionProposalTestCase):
    def envelopes(self):
        response = self.client.get(reverse("envelopes"), {"month": "2027-01"})
        return {p["category_name"]: p for p in response.json()["pots"]}

    def test_holds(self):
        pot = self.envelopes()["Spending money"]
        self.assertEqual(
            pot["rule"]["condition"],
            {"reserve_id": self.buffer.id, "reserve_name": "Buffer", "percent": 50, "holds": True, "amount_cents": 20000},
        )
        # The rule keeps its own amount, so editing it never saves the reduced one.
        self.assertEqual(pot["rule"]["amount_cents"], 40000)
        self.assertEqual(pot["proposal_cents"], 20000)

    def test_autofill_fills_the_reduced_proposal(self):
        url = reverse("fill-autofill", args=[self.spending.id, "2027-01"])
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertEqual(PotFill.objects.get(category=self.spending, month=JAN).amount_cents, 20000)

    def test_other_pots_have_none(self):
        self.assertIsNone(self.envelopes()["Buffer"]["rule"]["condition"])


class BufferMakingPotsFillLessTests(ConditionProposalTestCase):
    """"A buffer making pots fill less needs attention", in February 2027:
    the buffer ended January 3,000.00 below its 10,000.00 goal."""

    def setUp(self):
        super().setUp()
        self.fill(self.buffer, JAN, 700000)

    def holding(self, today=date(2027, 2, 10)):
        from .envelopes import envelope_month

        with patch("budgets.utils.today", lambda: today):
            return envelope_month(date(2027, 2, 1), today)["attention"]["buffers_holding"]

    def test_spending_money_halved(self):
        self.assertEqual(
            self.holding(),
            [
                {
                    "category_id": self.buffer.id,
                    "category_name": "Buffer",
                    "below_cents": 300000,
                    "pots": [{"category_id": self.spending.id, "category_name": "Spending money", "percent": 50}],
                }
            ],
        )

    def test_two_pots(self):
        hobbies = Category.objects.create(
            name="Hobbies", budget_kind=Kind.ADD_MONTHLY, condition_reserve=self.buffer, condition_percent=0
        )
        make_limit(category=hobbies, limit_cents=10000)
        pots = self.holding()[0]["pots"]
        self.assertEqual([(p["category_name"], p["percent"]) for p in pots], [("Hobbies", 0), ("Spending money", 50)])

    def test_nobody_depends_on_it(self):
        Category.objects.filter(pk=self.spending.pk).update(condition_reserve=None, condition_percent=None)
        self.assertEqual(self.holding(), [])

    def test_back_at_its_goal(self):
        PotFill.objects.filter(category=self.buffer).update(amount_cents=1000000)
        self.assertEqual(self.holding(), [])

    def test_on_the_overview(self):
        with patch("reports.views._today", lambda: date(2027, 2, 10)), patch("budgets.utils.today", lambda: date(2027, 2, 10)):
            body = self.client.get(reverse("report-overview"), {"month": "2027-02"}).json()
        self.assertEqual(body["attention"]["buffers_holding"][0]["category_name"], "Buffer")


class ConditionOnlyTests(ConditionTestCase):
    def test_a_save_up_pot_takes_a_condition_without_its_amounts(self):
        holiday = Category.objects.create(name="Holiday", budget_kind=Kind.SAVE_UP)
        make_limit(category=holiday, limit_cents=30000, cap_cents=200000)
        response = self.set_budget(holiday, kind="save_up", condition={"reserve_id": self.buffer.id, "percent": 50})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["condition"]["percent"], 50)
        self.assertEqual(response.json()["monthly_limits"]["cap_cents"], 200000)
