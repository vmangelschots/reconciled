from datetime import date

from accounts.models import Account, Loan
from budgets.models import Category
from households.context import household_context
from households.models import Household
from households.testing import TestCase

from .mapping import MappingError, NewAccount, NewCategory, read_mapping, suggest
from .reader import read_export
from .testing import ActualFile


class MappingTests(TestCase):
    def setUp(self):
        self.actual = ActualFile(self)
        self.bank = self.actual.account("Bank")
        self.house = self.actual.account("House", off_budget=True)
        self.groceries = self.actual.category("Groceries")
        self.salary = self.actual.category("Salary", "Income", income=True)
        self.actual.category("Never used")
        self.actual.row(self.bank, 20260101, -500, category=self.groceries)
        self.actual.row(self.bank, 20260101, 9000, category=self.salary)

    def export(self):
        return read_export(self.actual.save(), date(2026, 10, 1))

    def valid(self):
        return {
            "accounts": {"bank": {"create": {"name": "Bank", "type": "checking"}}, "house": {"skip": True}},
            "categories": {"groceries": {"skip": True}, "salary": {"skip": True}},
        }

    def problems(self, data):
        with self.assertRaises(MappingError) as caught:
            read_mapping(data, self.export())
        return "\n".join(caught.exception.problems)

    def test_suggests_the_same_name_and_otherwise_a_new_one(self):
        account = Account.objects.create(name="bank", account_type="checking", starting_balance_cents=0)
        food = Category.objects.create(name="Food")
        groceries = Category.objects.create(name="groceries", parent=food)
        found = suggest(self.export())
        self.assertEqual(found["accounts"]["bank"], {"name": "Bank", "balance": "85.00", "use": account.pk})
        self.assertEqual(found["accounts"]["house"]["create"], {"name": "House", "type": None})
        self.assertEqual(found["categories"]["groceries"], {"name": "Food: Groceries", "use": groceries.pk})
        self.assertEqual(
            found["categories"]["salary"]["create"], {"name": "Salary", "parent": "Income", "income": True}
        )
        self.assertNotIn("never used", found["categories"])

    def test_reads_an_edited_file(self):
        category = Category.objects.create(name="Shopping")
        data = self.valid()
        data["categories"]["groceries"] = {"use": category.pk}
        data["categories"]["salary"] = {"create": {"name": "Pay", "parent": "Work", "income": True}}
        mapping = read_mapping(data, self.export())
        self.assertEqual(mapping.accounts, {"bank": NewAccount("Bank", "checking"), "house": None})
        self.assertEqual(
            mapping.categories, {"groceries": category, "salary": NewCategory("Pay", "Work", True)}
        )

    def test_lists_every_missing_or_unclear_entry(self):
        data = self.valid()
        del data["accounts"]["house"]
        data["accounts"]["bank"] = {"create": {"name": "Bank", "type": None}}
        data["categories"]["groceries"] = {"use": 1, "skip": True}
        found = self.problems(data)
        for text in ("House has no entry", "needs a type", "Groceries needs exactly one"):
            self.assertIn(text, found)

    def test_refuses_tabs_and_tab_groups(self):
        group = Category.objects.create(name="Tabs", is_tab_group=True)
        tab = Category.objects.create(name="Groceries", parent=group)
        self.assertIn("create", suggest(self.export())["categories"]["groceries"])
        for entry in ({"use": group.pk}, {"use": tab.pk}, {"create": {"name": "Food", "parent": "Tabs"}}):
            with self.subTest(entry):
                data = self.valid()
                data["categories"]["groceries"] = entry
                self.assertIn("Groceries", self.problems(data))

    def test_refuses_another_households_rows(self):
        with household_context(Household.objects.create(name="Other")):
            account = Account.objects.create(name="Bank", account_type="checking", starting_balance_cents=0)
            category = Category.objects.create(name="Groceries")
        data = self.valid()
        data["accounts"]["bank"] = {"use": account.pk}
        data["categories"]["groceries"] = {"use": category.pk}
        found = self.problems(data)
        self.assertIn("accounts: Bank uses", found)
        self.assertIn("categories: Groceries uses", found)

    def test_refuses_one_account_for_two(self):
        account = Account.objects.create(name="Bank", account_type="checking", starting_balance_cents=0)
        data = self.valid()
        data["accounts"] = {"bank": {"use": account.pk}, "house": {"use": account.pk}}
        self.assertIn("use the same account", self.problems(data))

    def test_refuses_to_create_what_exists_or_mixes_income(self):
        food = Category.objects.create(name="Food")
        Category.objects.create(name="Groceries", parent=food)
        data = self.valid()
        data["categories"]["groceries"] = {"create": {"name": "groceries", "parent": "food"}}
        data["categories"]["salary"] = {"create": {"name": "Salary", "parent": "Food", "income": True}}
        found = self.problems(data)
        self.assertIn("exists already", found)
        self.assertIn("is not an Income category", found)

    def test_reads_how_a_loans_schedule_takes_over(self):
        bank = Account.objects.create(name="Bank", account_type="checking", starting_balance_cents=0)
        owed = Account.objects.create(name="Mortgage", account_type="loan", starting_balance_cents=0)
        data = self.valid()
        entry = {"from": "2020-02-01", "corrections": [{"date": "2021-06-10", "balance_cents": 5}], "link": {"3": "2021-06-30"}}
        data["accounts"]["house"] = {"use": owed.pk, "loan": entry}
        self.assertIn("no loan terms", self.problems(data))
        loan = Loan.objects.create(
            account=owed, principal_cents=100, annual_rate=0, term_months=10,
            first_payment_date=date(2022, 1, 1), paid_from=bank, setup_date=date(2026, 10, 1),
        )  # fmt: skip
        history = read_mapping(data, self.export()).loans["house"]
        self.assertEqual((history.loan, history.start), (loan, date(2020, 2, 1)))
        self.assertEqual(history.corrections, [(date(2021, 6, 10), 5, None)])
        self.assertEqual(history.links, {3: date(2021, 6, 30)})
        for broken in ({}, {"from": "x"}, {**entry, "corrections": [{"date": "2021-06-10", "balance_cents": 1.5}]}):
            with self.subTest(broken):
                data["accounts"]["house"]["loan"] = broken
                self.assertIn("can't be read", self.problems(data))
