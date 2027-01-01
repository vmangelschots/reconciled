"""Saving a budget sheet in one request - "The budget sheet saves everything
or nothing" of openspec/specs/budget-overview."""

from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from budgets.fixtures import make_limit
from households.context import household_context
from households.models import Household
from households.testing import TestCase
from transactions.tests_loans import LoanTestCase

from .models import Bill, BudgetSettings, Category, CategoryLimit

Kind = Category.BudgetKind
JAN = date(2027, 1, 1)
TODAY = date(2027, 1, 10)


@patch("budgets.utils.today", lambda: TODAY)
class SheetTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="saver", password="x"))
        settings = BudgetSettings.load()
        settings.start_month = JAN
        settings.save()
        self.pension = Category.objects.create(name="Pension", budget_kind=Kind.ADD_MONTHLY)
        make_limit(category=self.pension, limit_cents=20000)
        self.buffer = Category.objects.create(name="Emergency budget", budget_kind=Kind.SAVE_UP, is_reserve=True)
        make_limit(category=self.buffer, limit_cents=50000, cap_cents=1000000)
        self.gifts = Category.objects.create(name="Gifts")

    def save(self, category, **body):
        return self.client.put(reverse("category-save-sheet", args=[category.id]), body, format="json")

    def default(self, category):
        return CategoryLimit.objects.filter(category=category, month=None).latest("id")

    def assertSaved(self, response):
        self.assertEqual(response.status_code, 200, response.content)

    def assertRefused(self, response, field):
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn(field, response.json())

    def test_an_amount_and_a_toggle(self):
        response = self.save(
            self.pension,
            limit={"month": None, "limit_cents": 25000, "in_effect": "2027-01"},
            counts_as_saving=True,
        )
        self.assertSaved(response)
        self.assertTrue(response.json()["counts_as_saving"])
        self.assertEqual(self.default(self.pension).limit_cents, 25000)

    def test_each_part_alone(self):
        self.assertSaved(self.save(self.pension, rule={"kind": "top_up", "amount_cents": 30000}))
        self.pension.refresh_from_db()
        self.assertEqual(self.pension.budget_kind, Kind.TOP_UP)
        self.assertSaved(self.save(self.pension, limit={"month": "2027-02", "limit_cents": 100}))
        self.assertEqual(self.pension.limits.get(month=date(2027, 2, 1)).limit_cents, 100)
        self.assertSaved(self.save(self.pension, is_reserve=True))
        self.assertSaved(self.save(self.pension, counts_as_saving=True))
        self.pension.refresh_from_db()
        self.assertTrue(self.pension.is_reserve and self.pension.counts_as_saving)
        # The other parts stayed.
        self.assertEqual(self.pension.budget_kind, Kind.TOP_UP)
        self.assertEqual(self.default(self.pension).limit_cents, 30000)

    def test_nothing_changed(self):
        self.assertSaved(self.save(self.pension))

    def test_a_refused_part_saves_nothing(self):
        parent = Category.objects.create(name="Salary", budget_kind=Kind.INCOME)
        job = Category.objects.create(name="Job", parent=parent, budget_kind=Kind.INCOME)
        self.assertRefused(self.save(job, counts_as_saving=True), "counts_as_saving")
        # The amount goes first and is undone by the refused toggle.
        response = self.save(
            self.pension, limit={"month": None, "limit_cents": 25000, "in_effect": "2027-01"}, is_reserve=True
        )
        self.assertRefused(response, "is_reserve")
        self.assertEqual(self.default(self.pension).limit_cents, 20000)
        self.pension.refresh_from_db()
        self.assertFalse(self.pension.is_reserve)

    def test_refused_bills_keep_the_rule(self):
        response = self.save(
            self.pension, month="2027-01", rule={"kind": "bills"}, bills=[{"name": "", "day": 1, "amount_cents": 1}]
        )
        self.assertRefused(response, "bills")
        self.pension.refresh_from_db()
        self.assertEqual(self.pension.budget_kind, Kind.ADD_MONTHLY)
        self.assertEqual(self.default(self.pension).limit_cents, 20000)

    def test_a_refused_rule_keeps_the_buffer_and_its_dependents(self):
        self.pension.condition_reserve, self.pension.condition_percent = self.buffer, 50
        self.pension.save()
        response = self.save(self.buffer, is_reserve=False, rule={"kind": "add_monthly", "amount_cents": -1})
        self.assertRefused(response, "amount_cents")
        self.buffer.refresh_from_db()
        self.pension.refresh_from_db()
        self.assertTrue(self.buffer.is_reserve)
        self.assertEqual(self.pension.condition_reserve, self.buffer)

    def test_unmark_and_switch(self):
        self.pension.condition_reserve, self.pension.condition_percent = self.buffer, 50
        self.pension.save()
        self.assertSaved(self.save(self.buffer, is_reserve=False, rule={"kind": "add_monthly", "amount_cents": 50000}))
        self.buffer.refresh_from_db()
        self.pension.refresh_from_db()
        self.assertFalse(self.buffer.is_reserve)
        self.assertEqual(self.buffer.budget_kind, Kind.ADD_MONTHLY)
        self.assertIsNone(self.pension.condition_reserve)

    def test_mark_with_a_new_rule(self):
        response = self.save(
            self.gifts,
            rule={"kind": "save_up", "amount_cents": 0, "cap_cents": 200000},
            is_reserve=True,
            counts_as_saving=True,
        )
        self.assertSaved(response)
        self.gifts.refresh_from_db()
        self.assertTrue(self.gifts.is_reserve and self.gifts.counts_as_saving)
        self.assertEqual(self.default(self.gifts).cap_cents, 200000)

    def test_a_rule_switch_with_a_months_own_amount(self):
        response = self.save(
            self.pension,
            rule={"kind": "save_up", "amount_cents": 20000, "cap_cents": 500000, "condition": {"reserve_id": self.buffer.id, "percent": 50}},
            limit={"month": "2027-01", "limit_cents": 30000},
        )
        self.assertSaved(response)
        self.assertEqual(self.default(self.pension).limit_cents, 20000)
        self.assertEqual(self.pension.limits.get(month=JAN).limit_cents, 30000)
        self.assertEqual(response.json()["condition"]["percent"], 50)

    def test_switching_to_bills_with_its_bills(self):
        response = self.save(
            self.gifts, month="2027-01", rule={"kind": "bills"}, bills=[{"name": "Spotify", "day": 21, "amount_cents": 1099}]
        )
        self.assertSaved(response)
        self.assertEqual([b.name for b in Bill.objects.filter(category=self.gifts)], ["Spotify"])
        self.assertEqual(Bill.objects.get(category=self.gifts).from_month, JAN)

    def test_editing_bills_and_a_toggle(self):
        self.save(self.gifts, month="2027-01", rule={"kind": "bills"}, bills=[{"name": "A", "day": 1, "amount_cents": 100}])
        bill = Bill.objects.get(category=self.gifts)
        response = self.save(
            self.gifts,
            month="2027-01",
            bills=[{"id": bill.id, "name": "A", "day": 2, "amount_cents": 100}, {"name": "B", "day": 3, "amount_cents": 5}],
            counts_as_saving=True,
        )
        self.assertSaved(response)
        self.assertEqual({(b.name, b.day) for b in Bill.objects.filter(category=self.gifts)}, {("A", 2), ("B", 3)})

    def test_bad_shapes(self):
        self.assertRefused(self.save(self.pension, rule="top_up"), "rule")
        self.assertRefused(self.save(self.pension, limit=5), "limit")
        self.assertRefused(self.save(self.pension, is_reserve="yes"), "is_reserve")

    def test_tabs(self):
        group = Category.objects.create(name="Tabs", is_tab_group=True)
        tab = Category.objects.create(name="Neighbours", parent=group)
        for category in (group, tab):
            self.assertRefused(self.save(category, counts_as_saving=True), "detail")

    def test_another_households_category(self):
        with household_context(Household.objects.create(name="Other")):
            theirs = Category.objects.create(name="Theirs")
        self.assertEqual(self.save(theirs, counts_as_saving=True).status_code, 404)


class LoanSheetTests(LoanTestCase):
    def test_a_loan_category(self):
        self.set_up(category=self.mortgage_category)
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="owner", password="x"))
        url = reverse("category-save-sheet", args=[self.mortgage_category.id])
        for body in (
            {"rule": {"kind": "top_up", "amount_cents": 100}},
            {"limit": {"month": None, "limit_cents": 100}},
            {"bills": []},
            {"counts_as_saving": True},
        ):
            with self.subTest(body=body):
                self.assertEqual(self.client.put(url, body, format="json").status_code, 400)
