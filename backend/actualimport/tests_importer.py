from datetime import date
from unittest.mock import patch

from accounts.models import Account, Loan
from budgets.models import Category
from households.testing import TestCase
from reports.spending import counted_transactions
from transactions.loans import add_correction
from transactions.models import Transaction

from .importer import HALF_TRANSFERS, LOOSE_PAYMENTS, UNEVEN_SPLITS, Importer, ImportRefused
from .mapping import LoanHistory, Mapping, NewAccount, NewCategory
from .reader import read_export
from .testing import ActualFile

BEFORE = date(2026, 10, 1)


class ImporterTestCase(TestCase):
    def setUp(self):
        self.actual = ActualFile(self)
        self.bank = self.actual.account("Bank")
        self.groceries = self.actual.category("Groceries")
        self.food = Category.objects.create(name="Food shop")
        self.checking = self.account("Checking", "checking", 1000)
        self.accounts = {self.bank: self.checking}
        self.categories = {self.groceries: self.food}
        self.loans = {}

    def account(self, name, account_type, start):
        return Account.objects.create(name=name, account_type=account_type, starting_balance_cents=start)

    def run_import(self):
        export = read_export(self.actual.save(), BEFORE)
        return Importer(export, Mapping(self.accounts, self.categories, self.loans), BEFORE).run()

    def rows(self, account):
        """(date, amount, payee, category) of an account's lines, oldest first."""
        return [
            (t.date.isoformat(), t.amount_cents, t.payee, t.category)
            for t in Transaction.objects.ledger_rows().filter(account=account).order_by("date", "pk")
        ]

    def refused(self):
        with self.assertRaises(ImportRefused) as caught:
            self.run_import()
        return "\n".join(caught.exception.problems)


class PlainTests(ImporterTestCase):
    def test_an_existing_account_keeps_its_balance(self):
        Transaction.objects.create(account=self.checking, date=BEFORE, amount_cents=-50, payee="Later")
        self.actual.opening(self.bank, 20260101, 200)
        self.actual.row(self.bank, 20260102, 1100, "Work")
        self.actual.row(self.bank, 20260103, -300, None, self.groceries)
        report = self.run_import()
        self.checking.refresh_from_db()
        self.assertEqual(self.checking.starting_balance_cents, 200)
        self.assertEqual(self.checking.current_balance_cents, 950)
        self.assertEqual(
            self.rows(self.checking)[:2],
            [("2026-01-02", 1100, "Work", None), ("2026-01-03", -300, "No payee", self.food)],
        )
        self.assertEqual(report.gaps, [])
        self.assertEqual(report.outcomes, {"imported": 2, "starting balance": 1})

    def test_a_difference_with_actual_is_a_gap(self):
        self.actual.row(self.bank, 20260102, 900)
        report = self.run_import()
        self.checking.refresh_from_db()
        self.assertEqual([a.gap_cents for a in report.gaps], [100])
        self.assertEqual(self.checking.starting_balance_cents, 100)
        self.assertEqual(self.checking.current_balance_cents, 1000)

    def test_a_closed_account_is_created_and_archived(self):
        old = self.actual.account("Old", closed=True)
        self.accounts[old] = NewAccount("Old", "savings")
        self.actual.opening(old, 20250101, 700)
        self.actual.row(old, 20250102, -700)
        self.run_import()
        account = Account.objects.get(name="Old")
        self.assertTrue(account.archived)
        self.assertEqual((account.starting_balance_cents, account.current_balance_cents), (700, 0))
        self.checking.refresh_from_db()
        self.assertEqual(self.checking.starting_balance_cents, 1000)

    def test_a_new_account_must_end_at_zero(self):
        self.accounts[self.actual.account("Old")] = NewAccount("Old", "savings")
        self.actual.row("old", 20250102, 700)
        self.assertIn("Old has 7.00", self.refused())

    def test_creates_categories_under_their_group_once(self):
        Category.objects.create(name="Fun")
        for name in ("Books", "Games"):
            self.categories[self.actual.category(name)] = NewCategory(name, "fun", False)
            self.actual.row(self.bank, 20260102, -100, category=name.lower())
        self.categories[self.actual.category("Salary", "Income", income=True)] = NewCategory("Salary", "Work", True)
        self.actual.row(self.bank, 20260102, 1200, category="salary")
        report = self.run_import()
        self.assertEqual(
            sorted(Category.objects.filter(parent__name="Fun").values_list("name", flat=True)), ["Books", "Games"]
        )
        salary = Category.objects.get(name="Salary")
        self.assertEqual((salary.budget_kind, salary.parent.budget_kind), ("income", "income"))
        self.assertEqual((report.new_categories, report.new_pots), (4, 2))

    def test_skips_accounts_and_categories(self):
        other = self.actual.account("Other")
        self.accounts[other] = None
        self.categories[self.groceries] = None
        self.actual.row(other, 20260102, 50)
        self.actual.row(self.bank, 20260102, 1000, category=self.groceries)
        report = self.run_import()
        self.assertEqual(self.rows(self.checking), [("2026-01-02", 1000, "Shop", None)])
        self.assertEqual(report.skipped_accounts, ["Other: 1 rows, balance 0.50"])

    def test_leaves_out_zero_amounts(self):
        self.actual.row(self.bank, 20260102, 0)
        self.actual.row(self.bank, 20260102, 1000)
        report = self.run_import()
        self.assertEqual(len(self.rows(self.checking)), 1)
        self.assertEqual(report.outcomes["zero amount, left out"], 1)


class ValuedTests(ImporterTestCase):
    def setUp(self):
        super().setUp()
        self.actual.row(self.bank, 20260101, 1000)
        self.loan = self.actual.account("Loan", off_budget=True)
        self.owed = self.account("Mortgage", "loan", -8000)
        self.accounts[self.loan] = self.owed

    def values(self):
        return [
            (t.date.isoformat(), t.adjustment_value_cents, t.amount_cents)
            for t in Transaction.objects.filter(account=self.owed, is_adjustment=True).order_by("date")
        ]

    def test_an_opening_and_changes_become_one_value_a_day(self):
        self.actual.opening(self.loan, 20260101, -10000)
        self.actual.row(self.loan, 20260201, 1500, "correction")
        self.actual.row(self.loan, 20260201, 500, "correction")
        report = self.run_import()
        self.assertEqual(self.values(), [("2026-01-01", -10000, -10000), ("2026-02-01", -8000, 2000)])
        self.owed.refresh_from_db()
        self.assertEqual((self.owed.starting_balance_cents, self.owed.current_balance_cents), (0, -8000))
        self.assertEqual(report.outcomes["value change"], 3)

    def test_transfers_in_between_stay_transactions(self):
        self.actual.opening(self.loan, 20260101, -10000)
        self.actual.transfer(self.bank, self.loan, 20260115, 1200, self.groceries)
        self.actual.row(self.loan, 20260131, -200, "interest")
        self.owed.starting_balance_cents = -9000
        self.owed.save()
        self.checking.starting_balance_cents = -200
        self.checking.save()
        self.run_import()
        self.assertEqual(self.values(), [("2026-01-01", -10000, -10000), ("2026-01-31", -9000, -200)])
        paid = Transaction.objects.get(account=self.owed, is_adjustment=False)
        self.assertEqual((paid.amount_cents, paid.transfer_counterpart.category), (1200, self.food))

    def test_an_out_of_date_value_ends_at_reconcileds(self):
        self.actual.opening(self.loan, 20260101, -10000)
        Transaction.objects.create(account=self.owed, date=BEFORE, amount_cents=300, payee="Later")
        report = self.run_import()
        self.assertEqual(self.values()[-1], ("2026-09-30", -8000, 2000))
        self.owed.refresh_from_db()
        self.assertEqual(self.owed.current_balance_cents, -7700)
        self.assertEqual(report.gaps, [])

    def test_reports_count_no_value_changes(self):
        self.actual.opening(self.loan, 20260101, -10000)
        self.actual.row(self.loan, 20260201, 2000, "correction")
        self.categories[self.groceries] = None
        self.run_import()
        self.assertEqual([t.amount_cents for t in counted_transactions()], [1000])

    def test_an_account_without_rows_is_left_alone(self):
        self.run_import()
        self.owed.refresh_from_db()
        self.assertEqual(self.owed.starting_balance_cents, -8000)


class TransferTests(ImporterTestCase):
    def setUp(self):
        super().setUp()
        self.pot = self.actual.account("Pot")
        self.savings = self.account("Savings", "savings", 0)
        self.accounts[self.pot] = self.savings

    def test_links_the_exact_pairs(self):
        first = self.actual.transfer(self.bank, self.pot, 20260102, 500, target_day=20260104)
        second = self.actual.transfer(self.bank, self.pot, 20260104, 500, target_day=20260102)
        self.assertNotEqual(first, second)
        self.savings.starting_balance_cents = 1000
        self.savings.save()
        self.checking.starting_balance_cents = -1000
        self.checking.save()
        self.run_import()
        pairs = {
            (t.date.day, t.transfer_counterpart.date.day) for t in Transaction.objects.filter(account=self.checking)
        }
        self.assertEqual(pairs, {(2, 4), (4, 2)})
        for t in Transaction.objects.filter(account=self.savings):
            self.assertEqual((t.transfer_counterpart.transfer_counterpart, t.payee), (t, "Transfer from Checking"))

    def test_half_a_transfer_is_an_ordinary_row(self):
        self.accounts[self.pot] = None
        self.actual.transfer(self.bank, self.pot, 20260102, 500)
        self.actual.row(self.bank, 20260103, 1500)
        # Its other side falls on the boundary.
        self.accounts[self.actual.account("Later")] = self.account("Later", "savings", 0)
        self.actual.transfer(self.bank, "later", 20260930, 1, target_day=20261001)
        self.actual.row(self.bank, 20260930, 1)
        report = self.run_import()
        sent = Transaction.objects.get(amount_cents=-500)
        self.assertEqual((sent.payee, sent.transfer_counterpart), ("Transfer to Pot", None))
        self.assertEqual(len(report.notes[HALF_TRANSFERS]), 2)


class SplitTests(ImporterTestCase):
    def setUp(self):
        super().setUp()
        self.checking.starting_balance_cents = 0
        self.checking.save()

    def start(self, cents):
        self.actual.row(self.bank, 20260101, -cents, "Balance")

    def parts(self):
        split = Transaction.objects.get(date="2026-01-02", split_parent=None)
        return [(p.amount_cents, p.category) for p in split.parts.order_by("pk")]

    def test_an_ordinary_split(self):
        self.start(-300)
        self.actual.split(self.bank, 20260102, -300, [(-100, self.groceries), (-200, None)])
        report = self.run_import()
        self.assertEqual(self.parts(), [(-100, self.food), (-200, None)])
        self.assertEqual(report.outcomes, {"imported": 4})

    def test_a_transfer_part_is_linked(self):
        pot = self.actual.account("Pot")
        self.accounts[pot] = self.account("Savings", "savings", 200)
        self.start(-300)
        _, (_, part) = self.actual.split(self.bank, 20260102, -300, [(-100, self.groceries), (-200, None)])
        into = self.actual.row(pot, 20260102, 200, None, description="to-bank", transferred_id=part)
        self.actual.db.execute("UPDATE transactions SET transferred_id = ? WHERE id = ?", [into, part])
        self.run_import()
        received = Transaction.objects.get(account__name="Savings")
        self.assertEqual(received.transfer_counterpart.amount_cents, -200)
        self.assertIsNotNone(received.transfer_counterpart.split_parent)

    def test_zero_parts_are_dropped(self):
        self.start(-300)
        self.actual.split(self.bank, 20260102, -300, [(-100, self.groceries), (-200, None), (0, None)])
        self.run_import()
        self.assertEqual(len(self.parts()), 2)

    def test_what_the_parts_dont_cover_is_uncategorized(self):
        self.start(-300)
        self.actual.split(self.bank, 20260102, -300, [(-100, self.groceries), (-150, self.groceries)])
        report = self.run_import()
        self.assertEqual(self.parts(), [(-100, self.food), (-150, self.food), (-50, None)])
        self.assertEqual(len(report.notes[UNEVEN_SPLITS]), 1)

    def test_mixed_signs_and_single_parts_become_rows(self):
        self.start(-400)
        self.actual.split(self.bank, 20260102, -300, [(-500, self.groceries), (200, None)], "Market")
        self.actual.split(self.bank, 20260103, -100, [(-100, self.groceries), (0, None)], "Baker")
        report = self.run_import()
        self.assertEqual(
            self.rows(self.checking)[1:],
            [
                ("2026-01-02", -500, "Market", self.food),
                ("2026-01-02", 200, "Market", None),
                ("2026-01-03", -100, "Baker", self.food),
            ],
        )
        self.assertEqual(report.outcomes["split into separate rows"], 2)
        self.assertEqual(report.outcomes.total(), 7)


class LoanScheduleTests(ImporterTestCase):
    """1,000.00 without interest in ten installments from 15 March 2026:
    seven before the boundary, and one after it that was posted already."""

    def setUp(self):
        super().setUp()
        patcher = patch("actualimport.importer.today", return_value=date(2026, 10, 20))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.owed = self.account("Mortgage", "loan", -30000)
        self.loan = Loan.objects.create(
            account=self.owed, principal_cents=100000, annual_rate=0, term_months=10,
            first_payment_date=date(2026, 3, 15), paid_from=self.checking, setup_date=BEFORE,
        )  # fmt: skip
        Transaction.objects.create(account=self.checking, date=date(2026, 10, 15), amount_cents=-10000, payee="Bank")
        self.actual_loan = self.actual.account("Loan", off_budget=True)
        self.accounts[self.actual_loan] = self.owed
        self.loans[self.actual_loan] = self.history = LoanHistory(self.loan, date(2026, 3, 1))
        self.actual.opening(self.actual_loan, 20260301, -100000)
        self.checking.starting_balance_cents = -70000
        self.checking.save()

    def pay(self, months, cents=10000):
        for month in months:
            self.actual.transfer(self.bank, self.actual_loan, 20260016 + month * 100, cents, self.groceries)

    def principal(self):
        return {
            a.loan_installment: (a.date.isoformat(), a.amount_cents)
            for a in self.loan.adjustments.filter(loan_installment__gt=0)
        }

    def test_each_month_has_its_own_payment_and_principal(self):
        self.pay(range(3, 10))
        # A balance set by hand in Actual, which the schedule replaces.
        self.actual.row(self.actual_loan, 20260920, 500, "correction")
        report = self.run_import()
        self.assertEqual(
            self.principal(), {n: (f"2026-{n + 2:02}-{15 if n == 8 else 16}", 10000) for n in range(1, 9)}
        )
        self.owed.refresh_from_db()
        self.assertEqual((self.owed.starting_balance_cents, self.owed.current_balance_cents), (0, -20000))
        paid = Transaction.objects.get(account=self.checking, date=date(2026, 3, 16))
        self.assertEqual((paid.transfer_counterpart, paid.category, paid.payee), (None, self.food, "Transfer to Mortgage"))
        self.assertEqual(report.accounts[1].installments, 7)
        self.assertEqual(report.outcomes["replaced by the loan's schedule"], 9)
        self.assertEqual(report.notes, {})

    def test_a_correction_changes_the_payment(self):
        self.pay([3, 4])
        self.pay(range(5, 10), 9000)
        self.history.corrections = [(date(2026, 5, 1), 75000, 9000)]
        self.checking.starting_balance_cents = -65000
        self.checking.save()
        Transaction.objects.filter(account=self.checking).update(amount_cents=-9000)
        # What the bank said at the boundary, and the balance it gives today.
        self.owed.starting_balance_cents = -30000
        self.owed.save()
        add_correction(self.loan, date(2026, 10, 20), BEFORE, 30000, 9000)
        self.run_import()
        self.assertEqual([a[1] for a in self.principal().values()].count(9000), 6)
        self.owed.refresh_from_db()
        self.assertEqual(self.owed.current_balance_cents, -21000)

    def test_links_a_payment_of_another_amount_by_hand(self):
        self.pay([3], 10500)
        self.pay(range(4, 10))
        self.checking.starting_balance_cents = -70500
        self.checking.save()
        self.history.links = {1: date(2026, 3, 16)}
        report = self.run_import()
        self.assertTrue(self.loan.adjustments.get(loan_installment=1).loan_linked_by_hand)
        self.assertEqual(report.notes, {})

    def test_reports_a_payment_that_settles_nothing(self):
        self.pay([3], 10500)
        self.pay(range(4, 10))
        report = self.run_import()
        self.assertEqual(len(report.notes[LOOSE_PAYMENTS]), 1)

    def test_a_link_needs_its_payment(self):
        self.pay(range(3, 10))
        self.history.links = {1: date(2026, 3, 1)}
        self.assertIn("0 payments on 2026-03-01", self.refused())

    def test_refuses_a_schedule_that_doesnt_fit_the_boundary(self):
        self.pay(range(3, 9))
        self.assertIn("Mortgage has -400.00 on 2026-09-30, not -300.00", self.refused())
