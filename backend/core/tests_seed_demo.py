"""The demo seed used by the public demo environment. Plain Django TestCase:
the command binds its own household, and households.testing would hide a bug in
that."""

from datetime import date, timedelta
from io import StringIO

from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.test import TestCase

from accounts.models import Account, Loan
from budgets.envelopes import envelope_month
from budgets.models import Bill, BudgetSettings, Category, CategoryLimit, PotFill, YearlyBudget
from core.management.commands import seed_demo
from forecasting.expected import month_status
from forecasting.forecast import everyday_forecast
from forecasting.models import ExpectedItem
from households.context import household_context
from households.models import Household, Membership
from transactions import loans
from transactions.categorize import needs_review, uncategorized
from transactions.models import Transaction
from transactions.tabs import summarize, tab_rows

DEMO = "demo"
PASSWORD = "demo-pass-123"


def months_back(month, count):
    for _ in range(count):
        month = (month - timedelta(days=1)).replace(day=1)
    return month


class SeedDemoTests(TestCase):
    def seed(self, *args):
        out = StringIO()
        call_command("seed_demo", *args, stdout=out)
        return out.getvalue()

    def household(self):
        return household_context(Household.objects.get())

    def counts(self):
        with self.household():
            return {
                "accounts": Account.objects.count(),
                "loans": Loan.objects.count(),
                "transactions": Transaction.objects.count(),
                "categories": Category.objects.count(),
                "bills": Bill.objects.count(),
                "limits": CategoryLimit.objects.count(),
                "yearly": YearlyBudget.objects.count(),
                "fills": PotFill.objects.count(),
            }

    def ledger(self):
        """Every transaction as plain values, to compare two seeds."""
        with self.household():
            return list(
                Transaction.objects.order_by("date", "account__name", "payee", "amount_cents").values_list(
                    "account__name", "date", "payee", "amount_cents", "category__name", "category_confirmed",
                    "transfer_counterpart__account__name", "split_parent__payee",
                )
            )

    def test_seeds_a_demo_household_with_data_for_today(self):
        out = self.seed()

        self.assertEqual(Household.objects.count(), 1)
        household = Household.objects.get()
        self.assertEqual(household.name, "Demo")
        user = get_user_model().objects.get(username=DEMO)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertTrue(Membership.objects.filter(user=user, household=household).exists())
        self.assertIn(f"{DEMO} / {PASSWORD}", out)

        counts = self.counts()
        self.assertEqual(counts["accounts"], len(seed_demo.ACCOUNTS))
        self.assertEqual(counts["categories"], len(seed_demo.CATEGORIES))
        self.assertEqual(counts["bills"], len(seed_demo.BILLS))
        self.assertEqual(counts["loans"], 1)
        self.assertGreater(counts["transactions"], 150)
        with self.household():
            types = set(Account.objects.values_list("account_type", flat=True))
            self.assertTrue({"checking", "savings", "credit_card", "loan"} <= types)
            self.assertEqual(Account.objects.filter(account_type="checking").count(), 2)

    def test_seeded_dates_follow_the_day_it_runs(self):
        self.seed()
        today = date.today()
        month = today.replace(day=1)

        with self.household():
            self.assertFalse(Transaction.objects.filter(date__gt=today).exists())
            self.assertEqual(Transaction.objects.earliest("date").date.replace(day=1), months_back(month, 4))
            garage = Transaction.objects.get(payee="Garage Autopoint")
            self.assertEqual(garage.date, month.replace(day=min(2, today.day)))
            disney = Bill.objects.get(name="Disney+")
            self.assertEqual(disney.day, today.day - 3 if today.day > 3 else 1)
            # Paid every month but this one, so it shows as late.
            self.assertFalse(Transaction.objects.filter(payee="Disney+", date__gte=month).exists())
            self.assertEqual(Transaction.objects.filter(payee="Disney+").count(), 4)

    def test_months_of_history_with_income_bills_and_groceries(self):
        self.seed()
        month = date.today().replace(day=1)
        with self.household():
            for back in range(1, 5):
                start, end = months_back(month, back), months_back(month, back - 1)
                rows = Transaction.objects.filter(date__gte=start, date__lt=end)
                self.assertEqual(rows.filter(category__name="Salary").count(), 2, start)
                self.assertTrue(rows.filter(category__name="Energy", amount_cents=-16800).exists(), start)
                self.assertTrue(rows.filter(category__name="Internet & mobile").exists(), start)
                self.assertGreaterEqual(rows.filter(category__name="Groceries").count(), 6, start)

    def test_spending_varies(self):
        self.seed()
        with self.household():
            groceries = Transaction.objects.filter(category__name="Groceries", split_parent__isnull=True)
            self.assertGreaterEqual(len(set(groceries.values_list("payee", flat=True))), 4)
            self.assertGreater(len(set(groceries.values_list("amount_cents", flat=True))), groceries.count() // 2)

    def test_envelopes_start_three_months_back(self):
        self.seed()
        today = date.today()
        start = months_back(today.replace(day=1), 3)
        with self.household():
            self.assertEqual(BudgetSettings.load().start_month, start)
            kinds = set(Category.objects.values_list("budget_kind", flat=True))
            self.assertTrue({"top_up", "add_monthly", "yearly", "target", "save_up", "bills", "income"} <= kinds)
            maintenance = Category.objects.get(name="Car maintenance")
            self.assertEqual(
                sorted(PotFill.objects.filter(category=maintenance).values_list("month", flat=True)),
                [start, *(m for m in self.months_after(start, today))],
            )
            month = envelope_month(today.replace(day=1), today)
            self.assertEqual([p["category_name"] for p in month["attention"]["below_zero"]], ["Car maintenance"])
            self.assertIn("Salary", [c["category_name"] for c in month["income"]])
            pots = {p["category_name"]: p for p in month["pots"]}
            self.assertTrue(pots["Home"]["groups"])
            self.assertEqual((pots["Garden"]["kind"], pots["Gifts"]["kind"]), ("manual", "manual"))

    def months_after(self, start, today):
        month = start
        while True:
            month = (month + timedelta(days=32)).replace(day=1)
            if month > today:
                return
            yield month

    def test_transfers_between_own_accounts(self):
        self.seed()
        with self.household():
            moves = Transaction.objects.filter(payee="Naar dagelijkse rekening", transfer_counterpart__isnull=False)
            self.assertGreaterEqual(moves.count(), 3)
            for move in moves:
                self.assertEqual(move.transfer_counterpart.account.name, "Dagelijkse rekening")
                self.assertIsNone(move.category)
                self.assertIsNone(move.transfer_counterpart.category)
            self.assertTrue(
                Transaction.objects.filter(payee="Afrekening Visa", transfer_counterpart__account__name="Visa").exists()
            )
            # The pension plan is outside the budget: its side keeps the
            # category that counts as saving.
            pension = Transaction.objects.filter(payee="Pensioensparen", transfer_counterpart__isnull=False).first()
            self.assertEqual(pension.category.name, "Pension savings")

    def test_a_split_receipt(self):
        self.seed()
        with self.household():
            receipt = Transaction.objects.filter(parts__isnull=False).distinct().get(payee="Colruyt", amount_cents=-11240)
            parts = receipt.parts.order_by("amount_cents")
            self.assertEqual([p.category.name for p in parts], ["Groceries", "Household goods"])
            self.assertEqual(sum(p.amount_cents for p in parts), receipt.amount_cents)
            self.assertIsNone(receipt.category)

    def test_a_tab_with_an_open_balance(self):
        self.seed()
        with self.household():
            neighbours = Category.objects.get(name="Neighbours")
            self.assertTrue(neighbours.parent.is_tab_group)
            self.assertEqual(summarize(neighbours, tab_rows([neighbours])).balance_cents, 4500)
            work = Category.objects.get(name="Work expenses")
            self.assertEqual(summarize(work, tab_rows([work])).balance_cents, 0)

    def test_the_mortgage_is_paid_and_matched(self):
        self.seed()
        today = date.today()
        with self.household():
            loan = Loan.objects.get()
            self.assertEqual(loan.payment_category.name, "Mortgage")
            self.assertEqual(loan.paid_from.name, "Gezamenlijke rekening")
            due = [i for i in loans.schedule(loan) if loan.setup_date <= i.date <= today]
            self.assertGreaterEqual(len(due), 4)
            matched = Transaction.objects.filter(loan=loan, loan_payment__isnull=False)
            self.assertEqual(matched.count(), len(due))
            self.assertIsNone(loans.missed_installment(loan, today))
            # Matched payments take the loan's category.
            self.assertFalse(
                Transaction.objects.filter(payee="Hypotheek aflossing").exclude(category__name="Mortgage").exists()
            )

    def test_recent_transactions_wait_in_review(self):
        self.seed()
        with self.household():
            guess = needs_review().get()
            self.assertEqual((guess.payee, guess.category.name), ("Colruyt", "Groceries"))
            self.assertEqual(
                set(uncategorized().values_list("payee", flat=True)),
                {"SumUp *Marktkraam", "Naar dagelijkse rekening", "Van spaarrekening"},
            )

    def test_income_is_expected_in_the_forecast(self):
        self.seed()
        today = date.today()
        month = today.replace(day=1)
        with self.household():
            self.assertTrue(everyday_forecast(today, 30)["has_income"])
            items = ExpectedItem.objects.all()
            self.assertEqual(len(items), len(seed_demo.EXPECTED_INCOME))
            payees = {
                "Salary Noordkade Logistics": "Noordkade Logistics NV salaris",
                "Salary Atelier Verhulst": "Atelier Verhulst BV loon",
                "Child benefit": "Groeipakket",
            }
            for item in items:
                came = Transaction.objects.filter(payee=payees[item.name], date__gte=month).exists()
                # A salary that came this month is received; one still to
                # come is not recognised in the other salary's payment.
                self.assertEqual(month_status(item, today).status == "received", came, item.name)

    def test_the_same_day_gives_the_same_data(self):
        self.seed()
        first = self.ledger()
        self.seed("--reset")
        self.assertEqual(self.ledger(), first)

    def test_a_second_run_changes_nothing(self):
        self.seed()
        before = self.counts()
        out = self.seed()

        self.assertIn("exists already", out)
        self.assertEqual(Household.objects.count(), 1)
        self.assertEqual(self.counts(), before)

    def test_if_empty_does_nothing_when_a_household_exists(self):
        Household.objects.create(name="Real household")
        out = self.seed("--if-empty")

        self.assertIn("nothing to do", out)
        self.assertFalse(get_user_model().objects.filter(username=DEMO).exists())
        self.assertEqual(Household.objects.count(), 1)

    def test_if_empty_seeds_an_empty_installation(self):
        self.seed("--if-empty")

        self.assertEqual(Household.objects.count(), 1)
        self.assertTrue(get_user_model().objects.filter(username=DEMO).exists())

    def test_reset_removes_what_visitors_left_and_restores_the_login(self):
        self.seed()
        fresh = self.counts()
        user = get_user_model().objects.get(username=DEMO)
        user.set_password("a visitor changed this")
        user.save()
        with self.household():
            Transaction.objects.create(
                account=Account.objects.get(name="Gezamenlijke rekening"),
                date=date.today(),
                amount_cents=-100,
                payee="Visitors entry",
            )
        Household.objects.create(name="Another household")

        self.seed("--reset")

        self.assertEqual(Household.objects.count(), 1)
        self.assertEqual(Household.objects.get().name, "Demo")
        with self.household():
            self.assertFalse(Transaction.objects.filter(payee="Visitors entry").exists())
        self.assertIsNotNone(authenticate(username=DEMO, password=PASSWORD))
        self.assertEqual(list(get_user_model().objects.values_list("username", flat=True)), [DEMO])
        self.assertEqual(self.counts(), fresh)

    def test_reset_on_an_empty_installation_seeds(self):
        self.seed("--reset")

        self.assertEqual(Household.objects.count(), 1)
        self.assertTrue(get_user_model().objects.filter(username=DEMO).exists())

    def test_modes_are_mutually_exclusive(self):
        from django.core.management import CommandError

        with self.assertRaises(CommandError):
            call_command("seed_demo", "--reset", "--if-empty", stdout=StringIO())

    def test_a_buffer_reserve_and_pension(self):
        self.seed()
        with self.household():
            buffer = Category.objects.get(name="Emergency budget")
            self.assertEqual((buffer.is_reserve, buffer.budget_kind), (True, "save_up"))
            self.assertTrue(Category.objects.get(name="Pension savings").counts_as_saving)
            # Spending money halves while the buffer is below its goal.
            spending = Category.objects.get(name="Spending money")
            self.assertEqual((spending.condition_reserve, spending.condition_percent), (buffer, 50))
            today = date.today()
            month = envelope_month(today.replace(day=1), today)
            pots = {p["category_name"]: p for p in month["pots"]}
            condition = pots["Spending money"]["rule"]["condition"]
            self.assertEqual((condition["reserve_name"], condition["percent"]), ("Emergency budget", 50))
            self.assertEqual(
                [b["category_name"] for b in month["attention"]["buffers_holding"]], ["Emergency budget"]
            )
