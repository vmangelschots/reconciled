"""External transfers: a transfer between a budget account and an investment,
property or loan account can carry a category on its budget side - see
openspec/specs/account-transfers."""

from datetime import date

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from budgets.envelopes import pot_months, to_assign
from budgets.models import BudgetSettings, Category
from households.testing import TestCase

from .categorize import assign_category, needs_review
from .models import Transaction
from .transfers import TransferError, link_transfer

JAN = date(2027, 1, 1)


class ExternalTransferTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(get_user_model().objects.create_user(username="t", password="x"))
        settings = BudgetSettings.load()
        settings.start_month = JAN
        settings.save()
        self.crelan = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=500000)
        self.savings = Account.objects.create(name="Spaarrekening", account_type="savings", starting_balance_cents=0)
        self.funds = Account.objects.create(name="Funds", account_type="investment", starting_balance_cents=0)
        self.investing = Category.objects.create(name="Investing", budget_kind=Category.BudgetKind.MANUAL)
        self.groceries = Category.objects.create(name="Groceries")

    def transfer(self, account, cents, target):
        txn = Transaction.objects.create(account=account, date=date(2027, 1, 5), amount_cents=cents, payee="x")
        return link_transfer(txn, target)

    def set_category(self, txn, category):
        url = reverse("transaction-detail", args=[txn.id])
        return self.client.patch(url, {"category": category.id if category else None}, format="json")

    def test_investing_every_month(self):
        out, funds_side = self.transfer(self.crelan, -20000, self.funds)
        self.assertEqual(self.set_category(out, self.investing).status_code, 200)
        out.refresh_from_db()
        self.assertEqual((out.category, out.transfer_counterpart_id), (self.investing, funds_side.id))
        self.assertEqual(pot_months(JAN, JAN)[self.investing.id].spent_cents, 20000)

    def test_losing_the_category_keeps_the_link(self):
        out, funds_side = self.transfer(self.crelan, -20000, self.funds)
        self.set_category(out, self.investing)
        self.set_category(out, None)
        out.refresh_from_db()
        self.assertEqual((out.category, out.transfer_counterpart_id), (None, funds_side.id))

    def test_not_on_the_investment_side(self):
        _, funds_side = self.transfer(self.crelan, -20000, self.funds)
        response = self.set_category(funds_side, self.investing)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Crelan", str(response.json()["category"]))
        with self.assertRaises(TransferError):
            assign_category(funds_side, self.investing)

    def test_a_bond_matures(self):
        before = to_assign(JAN)
        self.transfer(self.savings, 1000000, self.funds)
        self.assertEqual(to_assign(JAN), before + 1000000)

    def test_picking_a_category_unlinks(self):
        out, savings_side = self.transfer(self.crelan, -50000, self.savings)
        self.set_category(out, self.groceries)
        out.refresh_from_db()
        self.assertIsNone(out.transfer_counterpart_id)

    def test_linking_keeps_the_budget_sides_category(self):
        txn = Transaction.objects.create(
            account=self.crelan, date=date(2027, 1, 5), amount_cents=-20000, payee="x", category=self.investing
        )
        out, _ = link_transfer(txn, self.funds)
        self.assertEqual(out.category, self.investing)

    def test_a_guess_does_not_survive_becoming_a_transfer(self):
        txn = Transaction.objects.create(
            account=self.crelan,
            date=date(2027, 1, 5),
            amount_cents=-20000,
            payee="x",
            category=self.groceries,
            category_confirmed=False,
            category_source=Transaction.CategorySource.HISTORY,
            category_reason="7 of 8",
        )
        out, funds_side = link_transfer(txn, self.funds)
        out.refresh_from_db()
        self.assertEqual((out.category, out.transfer_counterpart_id), (None, funds_side.id))
        self.assertEqual((out.category_confirmed, out.category_source, out.category_reason), (True, "manual", ""))
        self.assertFalse(needs_review().filter(pk=out.pk).exists())

    def test_a_guess_between_budget_accounts_leaves_review_too(self):
        txn = Transaction.objects.create(
            account=self.crelan,
            date=date(2027, 1, 5),
            amount_cents=-20000,
            payee="x",
            category=self.groceries,
            category_confirmed=False,
            category_source=Transaction.CategorySource.HISTORY,
        )
        out, _ = link_transfer(txn, self.savings)
        self.assertIsNone(out.category)
        self.assertFalse(needs_review().filter(pk=out.pk).exists())

    def test_not_in_the_spending_report(self):
        out, _ = self.transfer(self.crelan, -20000, self.funds)
        self.set_category(out, self.investing)
        response = self.client.get(reverse("report-category-spending"), {"month": "2027-01"})
        self.assertEqual(response.json()["categories"], [])

    def test_no_category_on_the_investment_side_unlinks(self):
        _, funds_side = self.transfer(self.crelan, -20000, self.funds)
        self.assertEqual(self.set_category(funds_side, None).status_code, 200)
        funds_side.refresh_from_db()
        self.assertIsNone(funds_side.transfer_counterpart_id)

    def test_the_ledger_knows_which_side_takes_a_category(self):
        out, funds_side = self.transfer(self.crelan, -20000, self.funds)
        mine = self.client.get(reverse("transaction-detail", args=[out.id])).json()["transfer"]
        theirs = self.client.get(reverse("transaction-detail", args=[funds_side.id])).json()["transfer"]
        self.assertEqual((mine["external"], mine["takes_category"]), (True, True))
        self.assertEqual((theirs["external"], theirs["takes_category"]), (True, False))
        internal, _ = self.transfer(self.crelan, -100, self.savings)
        info = self.client.get(reverse("transaction-detail", args=[internal.id])).json()["transfer"]
        self.assertEqual((info["external"], info["takes_category"]), (False, False))
