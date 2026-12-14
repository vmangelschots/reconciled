"""get_budget against the Budgets page's API."""

from budgets.fixtures import make_limit
from datetime import date
from unittest import mock

from accounts.models import Account
from budgets.models import Bill, BudgetSettings, Category, PotFill, YearlyBudget
from mcpserver import format as fmt
from transactions.models import Transaction

from .testing import ToolTestCase

TODAY = date(2026, 11, 19)


@mock.patch("budgets.utils.today", return_value=TODAY)
class BudgetToolTests(ToolTestCase):
    def setUp(self):
        super().setUp()
        BudgetSettings.objects.update_or_create(defaults={"start_month": date(2026, 10, 1)})
        account = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=0)
        self.groceries = Category.objects.create(name="Groceries", covers_subcategories=True)
        self.market = Category.objects.create(name="Market", parent=self.groceries)
        make_limit(category=self.groceries, limit_cents=40000)
        self.streaming = Category.objects.create(name="Streaming", budget_kind=Category.BudgetKind.BILLS)
        Bill.objects.create(category=self.streaming, name="Netflix", day=5, amount_cents=1799, from_month=date(2026, 1, 1))
        make = Transaction.objects.create
        make(account=account, date=date(2026, 11, 3), amount_cents=-12000, payee="AH", category=self.groceries)
        make(account=account, date=date(2026, 11, 8), amount_cents=-3000, payee="Markt", category=self.market)
        make(account=account, date=date(2026, 11, 5), amount_cents=-1799, payee="Netflix", category=self.streaming)

    def test_current_month(self, _today):
        tool = self.tool("get_budget")
        page = self.api.get("/api/budgets/envelopes/", {"month": "2026-11"}).json()
        self.assertEqual(tool["month"], "2026-11")
        by_id = {r["category_id"]: r for r in tool["pots"]}
        for row in page["pots"]:
            with self.subTest(category=row["category_name"]):
                mine = by_id[row["category_id"]]
                for key in ("filled", "spent", "available", "proposal"):
                    self.assertEqual(mine[key], fmt.money(row[f"{key}_cents"]), key)
        for key in ("to_assign", "shortfall", "waiting", "filled", "spent"):
            self.assertEqual(tool["headline"][key], fmt.money(page["headline"][f"{key}_cents"]), key)

    def test_a_parent_covers_its_subcategories(self, _today):
        body = self.tool("get_budget")
        rows = {r["category_name"]: r for r in body["pots"]}
        self.assertEqual(rows["Groceries"]["spent"], "150.00 EUR")
        self.assertEqual([s["category_name"] for s in rows["Groceries"]["spenders"]], ["Market"])
        self.assertNotIn("Market", rows)
        # Groceries 150 + Netflix 17.99, the market spending not twice.
        self.assertEqual(body["headline"]["spent"], "167.99 EUR")

    def test_bills(self, _today):
        rows = {r["category_name"]: r for r in self.tool("get_budget")["pots"]}
        streaming = rows["Streaming"]
        self.assertEqual(streaming["kind"], "bills")
        self.assertEqual(streaming["bills"][0]["name"], "Netflix")
        self.assertEqual(streaming["bills"][0]["paid_on"], "2026-11-05")
        self.assertEqual(streaming["unpaid"], "0.00 EUR")

    def test_yearly_budgets(self, _today):
        clothing = Category.objects.create(name="Clothing", budget_kind=Category.BudgetKind.YEARLY)
        YearlyBudget.objects.create(category=clothing, from_year=2026, amount_cents=120000)
        PotFill.objects.create(category=clothing, month=date(2026, 10, 1), amount_cents=30000)
        PotFill.objects.create(category=clothing, month=date(2026, 11, 1), amount_cents=10000)
        row = next(r for r in self.tool("get_budget")["pots"] if r["category_name"] == "Clothing")
        self.assertEqual(
            (row["rule"]["amount"], row["filled_this_year"], row["available"]),
            # Starting in October, 2026 holds three months of the year's amount.
            ("300.00 EUR", "400.00 EUR", "400.00 EUR"),
        )

    def test_before_the_start(self, _today):
        Transaction.objects.create(
            account=Account.objects.get(name="Crelan"), date=date(2026, 9, 4), amount_cents=-2500, payee="AH",
            category=self.groceries,
        )
        body = self.tool("get_budget", month="2026-09")
        self.assertFalse(body["started"])
        self.assertEqual(body["message"], "Envelopes start in October 2026.")
        spent = {c["category_name"]: c["spent"] for c in body["spending"]["categories"]}
        self.assertEqual(spent, {"Groceries": "25.00 EUR"})

    def test_the_buffer_through_mcp(self, _today):
        buffer = Category.objects.create(name="Emergency budget", budget_kind=Category.BudgetKind.SAVE_UP, is_reserve=True)
        make_limit(category=buffer, limit_cents=50000, cap_cents=1000000)
        PotFill.objects.create(category=buffer, month=date(2026, 10, 1), amount_cents=680000)
        body = self.tool("get_budget")
        page = self.api.get("/api/budgets/envelopes/", {"month": "2026-11"}).json()
        buffer = next(r for r in body["pots"] if r["category_name"] == "Emergency budget")["buffer"]
        self.assertEqual(
            (buffer["total"], buffer["goal"], buffer["below"]), ("6800.00 EUR", "10000.00 EUR", "3200.00 EUR")
        )
        self.assertEqual(body["headline"]["buffer_money"], fmt.money(page["headline"]["free_cents"]))
        self.assertEqual(body["headline"]["planned_money"], fmt.money(page["headline"]["earmarked_cents"]))
        self.assertNotIn("free", body["headline"])

    def test_halved_through_mcp(self, _today):
        buffer = Category.objects.create(name="Buffer", budget_kind=Category.BudgetKind.SAVE_UP, is_reserve=True)
        make_limit(category=buffer, limit_cents=50000, cap_cents=1000000)
        self.groceries.condition_reserve, self.groceries.condition_percent = buffer, 50
        self.groceries.save()
        body = self.tool("get_budget")
        groceries = next(r for r in body["pots"] if r["category_name"] == "Groceries")
        self.assertEqual(groceries["rule"]["amount"], "400.00 EUR")
        holding = body["attention"]["buffers_holding"]
        self.assertEqual(
            [(h["category_name"], h["below"], [p["category_name"] for p in h["pots"]]) for h in holding],
            [("Buffer", "10000.00 EUR", ["Groceries"])],
        )
        self.assertEqual(
            groceries["rule"]["condition"],
            {"buffer_id": buffer.id, "buffer_name": "Buffer", "percent": 50, "holds": True, "amount": "200.00 EUR"},
        )
        # Half of 400.00, minus nothing carried in from October.
        self.assertEqual(groceries["proposal"], "200.00 EUR")
