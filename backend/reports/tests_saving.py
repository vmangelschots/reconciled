"""The saving share of money out - openspec/specs/dashboard, "The saving share
of money out"."""

from datetime import date
from decimal import Decimal

from accounts.models import Account
from budgets.models import Category
from transactions.loans import compute_schedule, set_up_loan, sync_loan
from transactions.splits import SplitLine, save_split

from .saving import saving_by_month
from .tests import ReportTestCase

MAR = date(2026, 3, 1)


class SavingShareTests(ReportTestCase):
    def setUp(self):
        super().setUp()
        self.pension = Category.objects.create(name="Pension", counts_as_saving=True)
        self.groceries = Category.objects.create(name="Groceries")
        self.housing = Category.objects.create(name="Housing")
        self.mortgage_category = Category.objects.create(name="Mortgage", parent=self.housing)
        self.mortgage = Account.objects.create(name="Mortgage", account_type="loan", starting_balance_cents=0)
        self.loan = set_up_loan(
            self.mortgage,
            date(2026, 2, 20),
            principal_cents=100000,
            annual_rate=Decimal("6.00"),
            term_months=3,
            first_payment_date=date(2026, 3, 31),
            paid_from=self.checking,
            payment_category=self.mortgage_category,
        )
        self.first = compute_schedule(100000, Decimal("6.00"), 3, date(2026, 3, 31))[0]

    def pay_installment(self, on=date(2026, 3, 31)):
        payment = self.txn(-self.first.payment_cents, on, category=self.mortgage_category)
        sync_loan(self.loan, date(2026, 4, 5))
        return payment

    def test_pension_and_the_mortgage(self):
        self.txn(-15000, date(2026, 3, 3), category=self.pension)
        self.txn(-80000, date(2026, 3, 4), category=self.groceries)
        self.pay_installment()
        self.assertEqual(saving_by_month(MAR, MAR), {MAR: 15000 + self.first.principal_cents})
        self.assertEqual(self.in_out("2026-03")[0]["saving_cents"], 15000 + self.first.principal_cents)

    def test_interest_isnt_saving(self):
        self.pay_installment()
        self.assertGreater(self.first.interest_cents, 0)
        self.assertEqual(saving_by_month(MAR, MAR), {MAR: self.first.principal_cents})

    def test_an_unmatched_payment(self):
        self.txn(-12345, date(2026, 3, 31), category=self.mortgage_category)
        sync_loan(self.loan, date(2026, 4, 5))
        self.assertEqual(saving_by_month(MAR, MAR), {})
        self.assertEqual(self.in_out("2026-03")[0]["saving_cents"], 0)

    def test_a_split_counts_through_its_parts(self):
        row = self.txn(-20000, date(2026, 3, 8))
        save_split(row, [SplitLine(-5000, self.pension), SplitLine(-15000, self.groceries)])
        self.assertEqual(saving_by_month(MAR, MAR), {MAR: 5000})

    def test_a_subcategory_of_a_saving_category(self):
        employer = Category.objects.create(name="Employer plan", parent=self.pension)
        self.txn(-4000, date(2026, 3, 8), category=employer)
        self.assertEqual(saving_by_month(MAR, MAR), {MAR: 4000})

    def test_nothing_marked(self):
        self.txn(-80000, date(2026, 3, 4), category=self.groceries)
        self.assertEqual(self.in_out("2026-03")[0]["saving_cents"], 0)
