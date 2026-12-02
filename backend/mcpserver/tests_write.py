"""The write tools: add, categorize, split and unsplit. See
openspec/specs/mcp-server."""

from datetime import date

from accounts.models import Account
from budgets.models import Category
from transactions.categorize import review_groups
from transactions.models import Transaction
from transactions.splits import SplitLine, save_split
from transactions.transfers import link_transfer

from .testing import ToolTestCase


class WriteBase(ToolTestCase):
    can_write = True

    def setUp(self):
        super().setUp()
        self.checking = Account.objects.create(name="Checking", account_type="checking", starting_balance_cents=100000)
        self.savings = Account.objects.create(name="Savings", account_type="savings", starting_balance_cents=0)
        self.wallet = Account.objects.create(name="Wallet", account_type="cash", starting_balance_cents=5000)
        self.old = Account.objects.create(name="Old", account_type="checking", starting_balance_cents=0, archived=True)
        self.groceries = Category.objects.create(name="Groceries")
        self.household = Category.objects.create(name="Household")
        self.restaurants = Category.objects.create(name="Restaurants")
        self.transport = Category.objects.create(name="Transport")
        self.tabs = Category.objects.create(name="Tabs", is_tab_group=True)

    def txn(self, amount_cents, payee="Shop", account=None, day=1, **kwargs):
        return Transaction.objects.create(
            account=account or self.checking, date=date(2026, 11, day), amount_cents=amount_cents, payee=payee, **kwargs
        )

    def balance(self, name):
        accounts = {a["name"]: a["balance"] for a in self.tool("list_accounts")["accounts"]}
        return accounts[name]

    def parts(self, txn):
        return list(Transaction.objects.filter(split_parent=txn).order_by("pk"))


class AddTransactionTests(WriteBase):
    def test_a_cash_expense(self):
        added = self.tool(
            "add_transaction",
            account_id=self.wallet.id,
            date="2026-12-01",
            amount="-12.40",
            payee="Bakery",
            category_id=self.groceries.id,
            notes="Bread",
        )
        self.assertEqual(
            (added["account"], added["date"], added["amount"], added["payee"], added["category"], added["notes"]),
            ("Wallet", "2026-12-01", "-12.40 EUR", "Bakery", "Groceries", "Bread"),
        )
        self.assertFalse(added["category_confirmed"])
        self.assertEqual(self.balance("Wallet"), "37.60 EUR")
        self.assertTrue(Transaction.objects.filter(pk=added["id"], account=self.wallet).exists())

    def test_confirmed(self):
        added = self.tool(
            "add_transaction",
            account_id=self.wallet.id,
            date="2026-12-01",
            amount="-12.40",
            payee="Bakery",
            category_id=self.groceries.id,
            confirmed=True,
        )
        self.assertTrue(added["category_confirmed"])
        self.assertEqual(added["category_source"], "manual")

    def test_uncategorized(self):
        added = self.tool("add_transaction", account_id=self.wallet.id, date="2026-12-01", amount="20", payee="Gift")
        self.assertEqual((added["amount"], added["category"], added["category_confirmed"]), ("20.00 EUR", None, True))

    def test_archived_account(self):
        error = self.tool_error("add_transaction", account_id=self.old.id, date="2026-12-01", amount="-1", payee="X")
        self.assertIn("Archived accounts can't get new transactions", error)
        self.assertFalse(Transaction.objects.exists())

    def test_zero_amount(self):
        error = self.tool_error("add_transaction", account_id=self.wallet.id, date="2026-12-01", amount="0", payee="X")
        self.assertIn("amount must not be zero", error)

    def test_payee_required(self):
        error = self.tool_error("add_transaction", account_id=self.wallet.id, date="2026-12-01", amount="-1", payee="  ")
        self.assertIn("payee is required", error)

    def test_unknown_account_or_category(self):
        error = self.tool_error("add_transaction", account_id=999999, date="2026-12-01", amount="-1", payee="X")
        self.assertIn("no account with id 999999", error)
        error = self.tool_error(
            "add_transaction", account_id=self.wallet.id, date="2026-12-01", amount="-1", payee="X", category_id=999999
        )
        self.assertIn("no category with id 999999", error)
        self.assertFalse(Transaction.objects.exists())

    def test_tab_group_refused(self):
        error = self.tool_error(
            "add_transaction", account_id=self.wallet.id, date="2026-12-01", amount="-1", payee="X", category_id=self.tabs.id
        )
        self.assertIn("tab group", error)

    def test_both_category_and_transfer(self):
        error = self.tool_error(
            "add_transaction",
            account_id=self.checking.id,
            date="2026-12-01",
            amount="-1",
            payee="X",
            category_id=self.groceries.id,
            transfer_account_id=self.savings.id,
        )
        self.assertIn("not both", error)

    def test_a_transfer_creates_the_other_side(self):
        added = self.tool(
            "add_transaction",
            account_id=self.checking.id,
            date="2026-12-01",
            amount="-200.00",
            payee="To savings",
            transfer_account_id=self.savings.id,
        )
        self.assertTrue(added["is_transfer"])
        self.assertEqual(added["transfer_account"], "Savings")
        counterpart = Transaction.objects.get(account=self.savings)
        self.assertEqual((counterpart.amount_cents, counterpart.created_by_transfer), (20000, True))
        self.assertEqual(self.balance("Savings"), "200.00 EUR")

    def test_a_transfer_to_an_archived_account_adds_nothing(self):
        error = self.tool_error(
            "add_transaction",
            account_id=self.checking.id,
            date="2026-12-01",
            amount="-200.00",
            payee="To old",
            transfer_account_id=self.old.id,
        )
        self.assertIn("Archived accounts can't be used", error)
        self.assertFalse(Transaction.objects.exists())


class CategorizeTests(WriteBase):
    def test_several_at_once(self):
        rows = [self.txn(-250, "Bus"), self.txn(-300, "Train"), self.txn(-120, "Tram")]
        result = self.tool(
            "categorize_transactions", transaction_ids=[r.id for r in rows], category_id=self.transport.id, confirmed=True
        )
        self.assertEqual([t["category"] for t in result["transactions"]], ["Transport"] * 3)
        for row in rows:
            row.refresh_from_db()
            self.assertEqual((row.category, row.category_confirmed), (self.transport, True))

    def test_unconfirmed_shows_on_review_with_its_reason(self):
        pizza = self.txn(-6000, "Pizzeria")
        self.tool(
            "categorize_transactions",
            transaction_ids=[pizza.id],
            category_id=self.restaurants.id,
            reason="Payee is a restaurant",
        )
        pizza.refresh_from_db()
        self.assertEqual((pizza.category, pizza.category_confirmed, pizza.category_source), (self.restaurants, False, "ai"))
        group = next(g for g in review_groups() if g["source"] == "ai")
        self.assertEqual((group["category"], group["reason"]), (self.restaurants.id, "Payee is a restaurant"))

    def test_confirmed_counts_as_history(self):
        from transactions.categorize import categorize

        self.tool("categorize_transactions", transaction_ids=[self.txn(-500, "Bakery").id], category_id=self.groceries.id, confirmed=True)
        later = self.txn(-400, "Bakery", day=2)
        categorize([later])
        later.refresh_from_db()
        self.assertEqual(later.category, self.groceries)

    def test_a_part(self):
        supermarket = self.txn(-8500, "Supermarket")
        save_split(supermarket, [SplitLine(-6000, category=self.groceries), SplitLine(-2500, category=self.groceries)])
        first, second = self.parts(supermarket)
        self.tool("categorize_transactions", transaction_ids=[second.id], category_id=self.household.id)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.category, second.category), (self.groceries, self.household))

    def test_a_split_transaction_is_refused(self):
        supermarket = self.txn(-8500, "Supermarket")
        save_split(supermarket, [SplitLine(-6000, category=self.groceries), SplitLine(-2500)])
        error = self.tool_error("categorize_transactions", transaction_ids=[supermarket.id], category_id=self.household.id)
        self.assertIn("is split", error)
        self.assertIn("unsplit", error)

    def test_a_value_adjustment_is_refused(self):
        adjustment = self.txn(1000, "Value", is_adjustment=True, adjustment_value_cents=101000)
        error = self.tool_error("categorize_transactions", transaction_ids=[adjustment.id], category_id=self.groceries.id)
        self.assertIn("value adjustment", error)
        adjustment.refresh_from_db()
        self.assertIsNone(adjustment.category)

    def test_making_it_a_transfer_links_a_match(self):
        out = self.txn(-50000, "To savings", day=1)
        incoming = self.txn(50000, "From checking", account=self.savings, day=3)
        self.tool("categorize_transactions", transaction_ids=[out.id], transfer_account_id=self.savings.id)
        out.refresh_from_db()
        self.assertEqual(out.transfer_counterpart, incoming)

    def test_a_category_unlinks_a_transfer(self):
        out, counterpart = link_transfer(self.txn(-50000, "To savings"), self.savings)
        self.tool("categorize_transactions", transaction_ids=[out.id], category_id=self.groceries.id, confirmed=True)
        out.refresh_from_db()
        self.assertIsNone(out.transfer_counterpart)
        self.assertEqual(out.category, self.groceries)
        self.assertFalse(Transaction.objects.filter(pk=counterpart.pk).exists())

    def test_too_many(self):
        error = self.tool_error("categorize_transactions", transaction_ids=list(range(1, 102)), category_id=self.groceries.id)
        self.assertIn("at most 100", error)

    def test_an_unknown_id_changes_nothing(self):
        rows = [self.txn(-100), self.txn(-200)]
        error = self.tool_error(
            "categorize_transactions", transaction_ids=[rows[0].id, rows[1].id, 999999], category_id=self.groceries.id
        )
        self.assertIn("999999", error)
        for row in rows:
            row.refresh_from_db()
            self.assertIsNone(row.category)

    def test_a_refused_transfer_rolls_back_the_others(self):
        # The first links fine; the second is in Savings itself, which
        # link_transfer refuses only once it gets there.
        rows = [self.txn(-100, day=1), self.txn(-200, account=self.savings, day=2)]
        error = self.tool_error(
            "categorize_transactions", transaction_ids=[r.id for r in rows], transfer_account_id=self.savings.id
        )
        self.assertIn(f"Transaction {rows[1].id}: A transfer must go to a different account", error)
        for row in rows:
            row.refresh_from_db()
            self.assertIsNone(row.transfer_counterpart_id)
        self.assertEqual(Transaction.objects.count(), 2)

    def test_needs_a_target(self):
        error = self.tool_error("categorize_transactions", transaction_ids=[self.txn(-100).id])
        self.assertIn("Give a category_id or a transfer_account_id", error)


class SplitTests(WriteBase):
    def setUp(self):
        super().setUp()
        self.receipt = self.txn(-8500, "Supermarket")

    def test_a_supermarket_receipt(self):
        result = self.tool(
            "split_transaction",
            id=self.receipt.id,
            parts=[
                {"amount": "-60.00", "category_id": self.groceries.id},
                {"amount": "-25.00", "category_id": self.household.id, "notes": "soap"},
            ],
            confirmed=True,
        )
        self.assertTrue(result["is_split"])
        self.assertEqual(
            [(p["amount"], p["category"], p["notes"]) for p in result["parts"]],
            [("-60.00 EUR", "Groceries", ""), ("-25.00 EUR", "Household", "soap")],
        )

    def test_parts_must_add_up(self):
        error = self.tool_error(
            "split_transaction", id=self.receipt.id, parts=[{"amount": "-60.00"}, {"amount": "-20.00"}]
        )
        self.assertIn("add up", error)
        self.assertEqual(self.parts(self.receipt), [])

    def test_an_error_names_the_part(self):
        error = self.tool_error(
            "split_transaction", id=self.receipt.id, parts=[{"amount": "-90.00"}, {"amount": "5.00"}]
        )
        self.assertIn("parts[1]", error)

    def test_an_unknown_category_names_the_part(self):
        error = self.tool_error(
            "split_transaction", id=self.receipt.id, parts=[{"amount": "-60.00"}, {"amount": "-25.00", "category_id": 999999}]
        )
        self.assertIn("parts[1]: There is no category", error)

    def test_changing_a_split(self):
        save_split(self.receipt, [SplitLine(-6000, category=self.groceries), SplitLine(-2500, category=self.household)])
        result = self.tool(
            "split_transaction",
            id=self.receipt.id,
            parts=[{"amount": "-50.00", "category_id": self.groceries.id}, {"amount": "-35.00", "category_id": self.household.id}],
        )
        self.assertEqual([p["amount"] for p in result["parts"]], ["-50.00 EUR", "-35.00 EUR"])
        self.assertEqual(len(self.parts(self.receipt)), 2)

    def test_a_transfer_cant_be_split(self):
        out, _ = link_transfer(self.txn(-50000, "To savings"), self.savings)
        error = self.tool_error("split_transaction", id=out.id, parts=[{"amount": "-250"}, {"amount": "-250"}])
        self.assertIn("transfer can't be split", error)
        out.refresh_from_db()
        self.assertIsNotNone(out.transfer_counterpart_id)

    def test_a_value_adjustment_cant_be_split(self):
        adjustment = self.txn(1000, "Value", is_adjustment=True, adjustment_value_cents=101000)
        error = self.tool_error("split_transaction", id=adjustment.id, parts=[{"amount": "5"}, {"amount": "5"}])
        self.assertIn("value adjustment", error)

    def test_an_unconfirmed_part_is_on_review(self):
        self.tool(
            "split_transaction",
            id=self.receipt.id,
            parts=[{"amount": "-60.00", "category_id": self.groceries.id}, {"amount": "-25.00", "category_id": self.household.id}],
            reason="Receipt lists soap",
        )
        groups = [g for g in review_groups() if g["source"] == "ai"]
        self.assertEqual({g["category"] for g in groups}, {self.groceries.id, self.household.id})
        self.assertEqual({g["reason"] for g in groups}, {"Receipt lists soap"})

    def test_a_part_as_a_transfer(self):
        result = self.tool(
            "split_transaction",
            id=self.receipt.id,
            parts=[{"amount": "-60.00", "category_id": self.groceries.id}, {"amount": "-25.00", "transfer_account_id": self.savings.id}],
        )
        self.assertEqual(result["parts"][1]["transfer_account"], "Savings")
        self.assertEqual(Transaction.objects.get(account=self.savings).amount_cents, 2500)


class UnsplitTests(WriteBase):
    def setUp(self):
        super().setUp()
        self.dinner = self.txn(-6000, "Pizzeria")
        save_split(self.dinner, [SplitLine(-3000, category=self.restaurants), SplitLine(-3000)])

    def test_to_a_confirmed_category(self):
        result = self.tool("unsplit_transaction", id=self.dinner.id, category_id=self.restaurants.id, confirmed=True)
        self.assertEqual((result["is_split"], result["category"], result["category_confirmed"]), (False, "Restaurants", True))
        self.assertEqual(self.parts(self.dinner), [])

    def test_to_a_guess(self):
        result = self.tool("unsplit_transaction", id=self.dinner.id, category_id=self.restaurants.id, reason="Dinner")
        self.assertEqual((result["category"], result["category_confirmed"], result["category_source"]), ("Restaurants", False, "ai"))

    def test_to_nothing(self):
        result = self.tool("unsplit_transaction", id=self.dinner.id)
        self.assertEqual((result["is_split"], result["category"]), (False, None))

    def test_not_split(self):
        error = self.tool_error("unsplit_transaction", id=self.txn(-100).id)
        self.assertIn("isn't split", error)


class WriteToolListingTests(WriteBase):
    def test_the_write_tools_and_what_they_require(self):
        import json

        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        response = self.client.post(
            "/mcp", json.dumps(message), content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {self.secret}"
        )
        tools = {t["name"]: t for t in response.json()["result"]["tools"]}
        writers = {name: t for name, t in tools.items() if not t["annotations"]["readOnlyHint"]}
        self.assertEqual(
            {name: t["inputSchema"]["required"] for name, t in writers.items()},
            {
                "add_transaction": ["account_id", "date", "amount", "payee"],
                "categorize_transactions": ["transaction_ids"],
                "split_transaction": ["id", "parts"],
                "unsplit_transaction": ["id"],
            },
        )
        for name, t in writers.items():
            with self.subTest(tool=name):
                self.assertIn("confirmed", t["inputSchema"]["properties"])
                self.assertIn("destructiveHint", t["annotations"])
        self.assertIn("Review page", writers["categorize_transactions"]["inputSchema"]["properties"]["confirmed"]["description"])
        self.assertIn("search_transactions first", writers["add_transaction"]["description"])
        self.assertIn("parts by their own ids", writers["categorize_transactions"]["description"])
