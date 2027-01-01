"""The saving share of money out - openspec/specs/dashboard, "The saving share
of money out"."""

from datetime import date
from decimal import Decimal

from django.urls import reverse

from accounts.models import Account
from budgets.models import Category
from transactions.loans import compute_schedule, set_up_loan, sync_loan
from transactions.splits import SplitLine, save_split

from .saving import saving_by_month
from .tests import ReportTestCase

MAR = date(2026, 3, 1)


class SavingCase(ReportTestCase):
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


class SavingShareTests(SavingCase):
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


class NetAndSavedTests(SavingCase):
    """openspec/specs/spending-report, "Net and saved"."""

    def report(self, start="2026-03", end="2026-03"):
        return self.client.get(reverse("report-spending"), {"start": start, "end": end}).json()

    def salary(self, cents, on):
        self.txn(cents, on, category=Category.objects.get_or_create(name="Salary")[0])

    def test_pension_and_the_mortgage(self):
        self.salary(400000, date(2026, 3, 1))
        self.txn(-15000, date(2026, 3, 3), category=self.pension)
        self.txn(-80000, date(2026, 3, 4), category=self.groceries)
        self.pay_installment()
        report = self.report()
        spent = 15000 + 80000 + self.first.payment_cents
        into_saving = 15000 + self.first.principal_cents
        self.assertEqual(report["spending"]["cents"], [spent])
        self.assertEqual(report["net"]["cents"], [400000 - spent])
        self.assertEqual(report["into_saving"]["cents"], [into_saving])
        self.assertEqual(report["saved"]["cents"], [400000 - spent + into_saving])
        rate = round((400000 - spent + into_saving) * 100 / 400000)
        self.assertEqual(report["savings_rate"], {"percents": [rate], "total": rate})

    def test_saving_more_than_what_was_left(self):
        self.salary(300000, date(2026, 3, 1))
        self.txn(-60000, date(2026, 3, 3), category=self.pension)
        self.txn(-260000, date(2026, 3, 4), category=self.groceries)
        report = self.report()
        self.assertEqual(report["net"]["cents"], [-20000])
        self.assertEqual(report["saved"]["cents"], [40000])
        self.assertEqual(report["savings_rate"]["percents"], [13])

    def test_an_unmatched_payment(self):
        self.txn(-12345, date(2026, 3, 31), category=self.mortgage_category)
        sync_loan(self.loan, date(2026, 4, 5))
        report = self.report()
        self.assertEqual(report["into_saving"]["cents"], [0])
        self.assertEqual(report["saved"]["cents"], [-12345])

    def test_no_income(self):
        self.txn(-50000, date(2026, 3, 4), category=self.groceries)
        report = self.report()
        self.assertEqual(report["saved"]["cents"], [-50000])
        self.assertEqual(report["savings_rate"], {"percents": [None], "total": None})

    def test_total_and_average(self):
        for month in (2, 3):
            self.salary(100000, date(2026, month, 1))
        self.txn(-20000, date(2026, 3, 3), category=self.pension)
        report = self.report(start="2026-02")
        self.assertEqual(report["into_saving"], {"cents": [0, 20000], "total_cents": 20000, "avg_cents": 10000})
        self.assertEqual(report["saved"], {"cents": [100000, 100000], "total_cents": 200000, "avg_cents": 100000})
        self.assertEqual(report["savings_rate"]["total"], 100)
