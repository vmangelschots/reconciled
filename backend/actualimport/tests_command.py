"""The command as it is run. Plain Django TestCase: it binds its own household,
and households.testing would hide a bug in that."""

import json
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase

from accounts.models import Account, Loan
from banksync.sync import SYNC_LOCK
from budgets.envelopes import envelope_month, to_assign
from budgets.models import BudgetSettings, Category, PotFill
from households.context import household_context
from households.models import Household
from transactions.models import Transaction

from .importer import Importer
from .testing import ActualFile

START = date(2026, 10, 1)
TODAY = date(2026, 10, 20)


class CommandTests(TestCase):
    def setUp(self):
        self.household = Household.objects.create(name="Home")
        with household_context(self.household):
            self.checking = Account.objects.create(name="Bank", account_type="checking", starting_balance_cents=5000)
            self.food = Category.objects.create(name="Groceries")
            settings = BudgetSettings.load()
            settings.start_month = START
            settings.save()
            PotFill.objects.create(category=self.food, month=START, amount_cents=2000)
            self.txn(date(2026, 10, 5), -700, self.food)
            self.txn(date(2026, 10, 6), -100)

        self.actual = ActualFile(self)
        bank = self.actual.account("Bank")
        old = self.actual.account("Old", closed=True)
        groceries = self.actual.category("Groceries")
        books = self.actual.category("Books", "Fun")
        self.actual.opening(bank, 20250101, 1000)
        self.actual.row(bank, 20250102, 5000, "Work")
        self.actual.row(bank, 20250103, -600, category=groceries)
        self.actual.split(bank, 20250104, -400, [(-150, groceries), (-250, books)])
        self.actual.transfer(bank, old, 20250105, 300)
        self.actual.row(old, 20250106, -300, category=books)
        self.actual.row(bank, 20250107, 300)
        self.mapping = str(self.actual.folder / "mapping.json")

    def txn(self, day, cents, category=None):
        return Transaction.objects.create(
            account=self.checking, date=day, amount_cents=cents, payee="bank line", category=category
        )

    def call(self, *args, before=START):
        out = StringIO()
        call_command(
            "import_actual", str(self.actual.save()), "--household", str(self.household.pk), "--before",
            before.isoformat(), *args, stdout=out,
        )  # fmt: skip
        return out.getvalue()

    def run_import(self, *args, **kwargs):
        try:
            self.call("--write-mapping", self.mapping, **kwargs)
        except CommandError:
            pass  # Written by an earlier call in the same test.
        return self.call("--mapping", self.mapping, *args, **kwargs)

    def state(self):
        with household_context(self.household):
            return {
                "accounts": list(Account.objects.order_by("pk").values_list("pk", "name", "starting_balance_cents")),
                "categories": list(Category.objects.order_by("pk").values_list("pk", "name")),
                "rows": list(Transaction.objects.order_by("pk").values_list("pk", "amount_cents", "category")),
            }

    def figures(self):
        with household_context(self.household):
            month = envelope_month(START, TODAY)
            return {
                "balance": Account.objects.get(pk=self.checking.pk).current_balance_cents,
                "to_assign": to_assign(START),
                "food": [p["available_cents"] for p in month["pots"] if p["category_id"] == self.food.pk],
            }

    def refused(self, *args, **kwargs):
        before = self.state()
        with self.assertRaises(CommandError) as caught:
            self.run_import(*args, **kwargs)
        self.assertEqual(self.state(), before)
        return str(caught.exception)

    def test_a_dry_run_changes_nothing(self):
        before = self.state()
        self.assertIn("dry run", self.run_import())
        self.assertEqual(self.state(), before)

    def test_a_commit_keeps_balances_pots_and_to_assign(self):
        before = self.figures()
        out = self.run_import("--commit")
        self.assertIn("Imported.", out)
        self.assertEqual(self.figures(), before)
        with household_context(self.household):
            self.assertEqual(Transaction.objects.ledger_rows().filter(date__lt=START).count(), 7)
            self.assertEqual(Account.objects.get(name="Bank").starting_balance_cents, 1000)
        call_command("check_household_integrity", stdout=StringIO())

    def test_a_second_commit_is_refused(self):
        self.run_import("--commit")
        self.assertIn("7 transactions before 2026-10-01", self.refused("--commit"))

    def test_a_boundary_after_the_start_month_is_refused(self):
        self.assertIn("Budgeting starts on 2026-10-01", self.refused(before=date(2026, 10, 2)))

    def test_a_row_before_the_boundary_must_be_named(self):
        with household_context(self.household):
            early = self.txn(date(2026, 9, 30), -250)
            later = Transaction.objects.get(date=date(2026, 10, 5))
        before = self.figures()
        self.assertIn(f"{early.pk}: 2026-09-30 Bank bank line -2.50", self.refused("--commit"))
        self.assertIn(
            "needs no exception", self.refused("--allow-before", str(early.pk), "--allow-before", str(later.pk))
        )
        self.run_import("--commit", "--allow-before", str(early.pk))
        self.assertEqual(self.figures(), before)
        early.refresh_from_db()
        self.assertEqual((early.date, early.amount_cents), (date(2026, 9, 30), -250))

    def test_a_row_in_a_valued_account_cant_be_allowed(self):
        with household_context(self.household):
            house = Account.objects.create(name="House", account_type="property", starting_balance_cents=0)
            row = Transaction.objects.create(account=house, date=date(2026, 9, 30), amount_cents=1, payee="x")
        self.assertIn("can't be allowed", self.refused("--allow-before", str(row.pk)))

    def test_a_gap_needs_permission(self):
        self.actual.row("bank", 20250108, 40)
        self.assertIn("GAP: Reconciled had -0.40 more", self.run_import())
        self.assertIn("--allow-gaps", self.refused("--commit"))
        before = self.figures()
        self.run_import("--commit", "--allow-gaps")
        self.assertEqual(self.figures(), before)

    def test_a_running_sync_stops_it(self):
        self.run_import()
        other = connection.copy()
        self.addCleanup(other.close)
        with other.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s::int, %s::int)", [SYNC_LOCK, self.household.pk])
        self.assertIn("sync or restore is running", self.refused("--commit"))

    def test_a_failed_check_rolls_everything_back(self):
        write = Importer._write

        def write_too_much(importer, written):
            write(importer, written)
            Transaction.objects.create(account=self.checking, date=START, amount_cents=-5, payee="x", category=self.food)

        with patch.object(Importer, "_write", write_too_much):
            found = self.refused("--commit")
        self.assertIn("the balance of Bank", found)
        self.assertIn("the pot Groceries", found)

    def test_an_imported_payment_cant_settle_an_installment(self):
        with household_context(self.household):
            house = Account.objects.create(name="Loan", account_type="loan", starting_balance_cents=-10000)
            Loan.objects.create(
                account=house, principal_cents=10000, annual_rate=0, term_months=10,
                first_payment_date=date(2026, 10, 2), paid_from=self.checking, setup_date=START,
            )  # fmt: skip
        self.actual.row("bank", 20260930, -1000)
        self.actual.row("bank", 20260930, 1000)
        with patch("actualimport.importer.today", return_value=TODAY):
            self.assertIn("the balance of Loan", self.refused("--commit"))

    def test_the_mapping_isnt_overwritten(self):
        self.call("--write-mapping", self.mapping)
        with self.assertRaisesMessage(CommandError, "Can't write"):
            self.call("--write-mapping", self.mapping)
        with open(self.mapping) as file:
            self.assertEqual(json.load(file)["accounts"]["bank"]["use"], self.checking.pk)
