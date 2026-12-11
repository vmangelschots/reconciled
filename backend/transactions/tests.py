from django.contrib.auth import get_user_model
from households.testing import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account
from budgets.models import Category

from .models import Transaction


class TransactionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        user = get_user_model().objects.create_user(username="budgeter", password="x")
        self.client.force_authenticate(user=user)
        self.account = Account.objects.create(
            name="Main Checking", account_type="checking", starting_balance_cents=100000
        )

    def test_create_expense_decreases_account_balance(self):
        response = self.client.post(
            reverse("transaction-list"),
            {
                "account": self.account.id,
                "date": "2026-01-15",
                "amount_cents": -4250,
                "payee": "Grocery Store",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.account.refresh_from_db()
        self.assertEqual(self.account.current_balance_cents, 100000 - 4250)

    def test_zero_amount_is_rejected(self):
        response = self.client.post(
            reverse("transaction-list"),
            {
                "account": self.account.id,
                "date": "2026-01-15",
                "amount_cents": 0,
                "payee": "Oops",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Transaction.objects.count(), 0)

    def test_missing_amount_is_rejected(self):
        response = self.client.post(
            reverse("transaction-list"),
            {"account": self.account.id, "date": "2026-01-15", "payee": "Oops"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_editing_amount_updates_balance(self):
        transaction = Transaction.objects.create(
            account=self.account, date="2026-01-15", amount_cents=-4250, payee="Grocery Store"
        )
        response = self.client.patch(
            reverse("transaction-detail", args=[transaction.id]),
            {"amount_cents": -4500},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.account.refresh_from_db()
        self.assertEqual(self.account.current_balance_cents, 100000 - 4500)

    def test_account_cannot_be_changed_on_edit(self):
        other_account = Account.objects.create(
            name="Savings", account_type="savings", starting_balance_cents=0
        )
        transaction = Transaction.objects.create(
            account=self.account, date="2026-01-15", amount_cents=-4250, payee="Grocery Store"
        )
        response = self.client.patch(
            reverse("transaction-detail", args=[transaction.id]),
            {"account": other_account.id},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_deleting_transaction_restores_balance(self):
        transaction = Transaction.objects.create(
            account=self.account, date="2026-01-15", amount_cents=-4250, payee="Grocery Store"
        )
        response = self.client.delete(reverse("transaction-detail", args=[transaction.id]))
        self.assertEqual(response.status_code, 204)
        self.account.refresh_from_db()
        self.assertEqual(self.account.current_balance_cents, 100000)

    def test_uncategorized_transaction_excluded_from_category_filter(self):
        groceries = Category.objects.create(name="Groceries")
        Transaction.objects.create(
            account=self.account,
            date="2026-01-15",
            amount_cents=-4250,
            payee="Grocery Store",
            category=groceries,
        )
        Transaction.objects.create(
            account=self.account, date="2026-01-16", amount_cents=-1000, payee="Misc"
        )

        all_response = self.client.get(reverse("transaction-list"))
        self.assertEqual(len(all_response.json()), 2)

        filtered_response = self.client.get(reverse("transaction-list"), {"category": groceries.id})
        payees = [t["payee"] for t in filtered_response.json()]
        self.assertEqual(payees, ["Grocery Store"])

    def test_filter_by_date_range_and_category(self):
        groceries = Category.objects.create(name="Groceries")
        other = Category.objects.create(name="Other")
        Transaction.objects.create(
            account=self.account, date="2026-01-10", amount_cents=-1000, payee="In range",
            category=groceries,
        )
        Transaction.objects.create(
            account=self.account, date="2026-02-10", amount_cents=-1000, payee="Out of range",
            category=groceries,
        )
        Transaction.objects.create(
            account=self.account, date="2026-01-12", amount_cents=-1000, payee="Wrong category",
            category=other,
        )

        response = self.client.get(
            reverse("transaction-list"),
            {"date_from": "2026-01-01", "date_to": "2026-01-31", "category": groceries.id},
        )
        payees = [t["payee"] for t in response.json()]
        self.assertEqual(payees, ["In range"])


class CategoryConfirmationTests(TestCase):
    """Writing a category through the API confirms it - see
    openspec/specs/auto-categorization and the transactions spec."""

    def setUp(self):
        self.client = APIClient()
        user = get_user_model().objects.create_user(username="budgeter", password="x")
        self.client.force_authenticate(user=user)
        self.account = Account.objects.create(
            name="Main Checking", account_type="checking", starting_balance_cents=0
        )
        self.groceries = Category.objects.create(name="Groceries")
        self.household = Category.objects.create(name="Household")
        self.txn = Transaction.objects.create(
            account=self.account,
            date="2026-10-02",
            amount_cents=-3810,
            payee="CARREFOUR MARKET 1234",
            category=self.groceries,
            category_confirmed=False,
            category_source=Transaction.CategorySource.HISTORY,
        )

    def patch(self, data):
        response = self.client.patch(
            reverse("transaction-detail", args=[self.txn.id]), data, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        return response

    def test_existing_and_new_rows_default_to_confirmed_manual(self):
        txn = Transaction.objects.create(
            account=self.account, date="2026-10-02", amount_cents=-100, payee="Shop"
        )
        self.assertTrue(txn.category_confirmed)
        self.assertEqual(txn.category_source, "manual")

    def test_fields_are_exposed_read_only(self):
        response = self.patch({"category_confirmed": True, "category_source": "manual"})
        self.assertEqual(response.data["category_confirmed"], False)
        self.assertEqual(response.data["category_source"], "history")
        self.assertFalse(self.txn.category_confirmed)

    def test_patching_a_different_category_confirms_it_as_manual(self):
        self.patch({"category": self.household.id})
        self.assertEqual(self.txn.category, self.household)
        self.assertTrue(self.txn.category_confirmed)
        self.assertEqual(self.txn.category_source, "manual")

    def test_patching_the_same_category_confirms_it_and_keeps_the_source(self):
        self.patch({"category": self.groceries.id})
        self.assertTrue(self.txn.category_confirmed)
        self.assertEqual(self.txn.category_source, "history")

    def test_notes_only_patch_leaves_a_guess_unconfirmed(self):
        self.patch({"notes": "weekly shop"})
        self.assertFalse(self.txn.category_confirmed)
        self.assertEqual(self.txn.category_source, "history")

    def test_clearing_the_category_leaves_confirmed_manual(self):
        self.patch({"category": None})
        self.assertIsNone(self.txn.category)
        self.assertTrue(self.txn.category_confirmed)
        self.assertEqual(self.txn.category_source, "manual")

    def test_saving_the_edit_form_confirms_the_category(self):
        # The edit form sends every field, the unchanged category included.
        self.patch(
            {
                "date": "2026-10-02",
                "amount_cents": -3810,
                "payee": "CARREFOUR MARKET 1234",
                "category": self.groceries.id,
                "notes": "changed only the notes",
            }
        )
        self.assertEqual(self.txn.category, self.groceries)
        self.assertTrue(self.txn.category_confirmed)

    def test_creating_with_a_category_is_confirmed_manual(self):
        response = self.client.post(
            reverse("transaction-list"),
            {
                "account": self.account.id,
                "date": "2026-10-03",
                "amount_cents": -500,
                "payee": "Bakery",
                "category": self.groceries.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["category_confirmed"])
        self.assertEqual(response.data["category_source"], "manual")

    def test_reason_is_exposed_read_only(self):
        self.txn.category_source = Transaction.CategorySource.AI
        self.txn.category_reason = "Supermarket chain"
        self.txn.save()
        response = self.patch({"category_reason": "something else"})
        self.assertEqual(response.data["category_reason"], "Supermarket chain")

    def test_picking_a_different_category_clears_the_reason(self):
        self.txn.category_source = Transaction.CategorySource.AI
        self.txn.category_reason = "Supermarket chain"
        self.txn.save()
        self.patch({"category": self.household.id})
        self.assertEqual(self.txn.category_reason, "")
        self.assertEqual(self.txn.category_source, "manual")

    def test_re_picking_the_same_category_keeps_the_reason(self):
        self.txn.category_source = Transaction.CategorySource.AI
        self.txn.category_reason = "Supermarket chain"
        self.txn.save()
        self.patch({"category": self.groceries.id})
        self.assertTrue(self.txn.category_confirmed)
        self.assertEqual(self.txn.category_source, "ai")
        self.assertEqual(self.txn.category_reason, "Supermarket chain")


class AllAccountsListTests(TestCase):
    """The list behind the All accounts ledger - see specs/transactions,
    "All accounts ledger" and "Including subcategories in the category
    filter"."""

    def setUp(self):
        from .splits import SplitLine, save_split

        self.client = APIClient()
        user = get_user_model().objects.create_user(username="budgeter", password="x")
        self.client.force_authenticate(user=user)
        self.crelan = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=0)
        self.old = Account.objects.create(name="Old", account_type="checking", starting_balance_cents=0, archived=True)
        self.food = Category.objects.create(name="Food")
        self.restaurants = Category.objects.create(name="Restaurants", parent=self.food)
        self.groceries = Category.objects.create(name="Groceries")
        Transaction.objects.create(
            account=self.crelan, date="2026-12-01", amount_cents=-1000, payee="Food own", category=self.food
        )
        Transaction.objects.create(
            account=self.old, date="2026-12-02", amount_cents=-2000, payee="Restaurant", category=self.restaurants
        )
        Transaction.objects.create(
            account=self.crelan, date="2026-12-03", amount_cents=-3000, payee="Shop", category=self.groceries
        )
        split = Transaction.objects.create(account=self.crelan, date="2026-12-04", amount_cents=-5000, payee="Mixed")
        save_split(
            split,
            [SplitLine(amount_cents=-4000, category=self.groceries), SplitLine(amount_cents=-1000, category=self.restaurants)],
        )

    def payees(self, **params):
        response = self.client.get(reverse("transaction-list"), params)
        self.assertEqual(response.status_code, 200)
        return sorted(t["payee"] for t in response.json())

    def test_a_parent_with_its_subcategories(self):
        self.assertEqual(
            self.payees(category=self.food.id, with_subcategories="1"), ["Food own", "Mixed", "Restaurant"]
        )

    def test_the_parent_alone_without_the_flag(self):
        self.assertEqual(self.payees(category=self.food.id), ["Food own"])

    def test_a_leaf_with_the_flag(self):
        self.assertEqual(self.payees(category=self.groceries.id, with_subcategories="1"), ["Mixed", "Shop"])

    def test_every_account_without_tab_rows(self):

        tab = Account.objects.create(name="Tabs", account_type="checking", starting_balance_cents=0, is_off_bank=True)
        Transaction.objects.create(account=tab, date="2026-12-05", amount_cents=-700, payee="On a tab")
        self.assertEqual(self.payees(), ["Food own", "Mixed", "Restaurant", "Shop"])

    def test_rows_carry_their_account_name(self):
        rows = self.client.get(reverse("transaction-list"), {"category": self.restaurants.id}).json()
        self.assertEqual([(r["payee"], r["account_name"]) for r in rows], [("Mixed", "Crelan"), ("Restaurant", "Old")])
