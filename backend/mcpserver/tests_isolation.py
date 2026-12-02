"""mcp-server, "One household per request": every tool, called with a token
for household A, never shows household B's rows - B is seeded with a row of
everything by households.tests_isolation."""

import json

from django.contrib.auth import get_user_model
from django.core import serializers

from households.context import household_context
from households.tests_isolation import MARKER, Case, scoped_models

from .models import AccessToken
from .registry import TOOLS

# Arguments that make each tool read as much as it can. A new tool must be
# added here, or the test below fails.
ARGUMENTS = {
    "list_accounts": {"include_archived": True},
    "list_categories": {},
    "search_transactions": {"limit": 200},
    "get_transaction": None,  # by id: see test_a_foreign_id_answers_like_a_missing_one
    "get_budget": {"month": "2026-01"},
    "get_overview": {"month": "2026-01"},
    "get_spending_report": {"start": "2025-12", "end": "2026-11"},
    "get_forecast": {"days": 365},
    "get_year_plan": {"year": 2027},
    "get_net_worth_history": {"months": 600},
    "list_loans": {},
    "list_tabs": {},
}


# The write tools, each called with household B's ids wherever it takes one.
# Built per test from (mine, theirs) seeds. A new write tool must be added here.
def write_calls(mine, theirs):
    my_txn, their_txn = mine["txn"].pk, theirs["txn"].pk
    my_account, their_account = mine["account"].pk, theirs["account"].pk
    their_category = theirs["category"].pk
    add = {"date": "2026-12-01", "amount": "-1.00", "payee": "x"}
    return {
        "add_transaction": [
            {**add, "account_id": their_account},
            {**add, "account_id": my_account, "category_id": their_category},
            {**add, "account_id": my_account, "transfer_account_id": their_account},
        ],
        "categorize_transactions": [
            {"transaction_ids": [their_txn], "category_id": mine["category"].pk},
            {"transaction_ids": [my_txn], "category_id": their_category},
            {"transaction_ids": [my_txn], "transfer_account_id": their_account},
        ],
        "split_transaction": [
            {"id": their_txn, "parts": [{"amount": "-2.50"}, {"amount": "-2.50"}]},
            {"id": my_txn, "parts": [{"amount": "-2.50", "category_id": their_category}, {"amount": "-2.50"}]},
            {"id": my_txn, "parts": [{"amount": "-2.50", "transfer_account_id": their_account}, {"amount": "-2.50"}]},
        ],
        "unsplit_transaction": [
            {"id": their_txn},
            {"id": my_txn, "category_id": their_category},
        ],
    }


class _Row:
    pk = 0


WRITE_TOOLS = set(write_calls(*[{"txn": _Row, "account": _Row, "category": _Row}] * 2))


class ToolIsolationTests(Case):
    def setUp(self):
        super().setUp()
        user = get_user_model().objects.get(username="attacker")
        _, self.secret = AccessToken.issue(user, self.a, "Attacker", can_write=True)

    def call(self, name, arguments):
        message = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        response = self.client.post(
            "/mcp", json.dumps(message), content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {self.secret}"
        )
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_every_tool_is_covered(self):
        self.assertEqual(set(TOOLS), set(ARGUMENTS) | WRITE_TOOLS, "Add the new tool to ARGUMENTS or write_calls")
        self.assertEqual({t.name for t in TOOLS.values() if t.writes}, WRITE_TOOLS)

    def snapshot_a(self):
        with household_context(self.a):
            return {
                model._meta.label: serializers.serialize("json", model.objects.order_by("pk"))
                for model in scoped_models()
            }

    def test_no_write_reaches_the_other_household(self):
        ours = self.snapshot_a()
        for name, calls in write_calls(self.mine, self.theirs).items():
            for arguments in calls:
                with self.subTest(tool=name, arguments=arguments):
                    body = json.loads(self.call(name, arguments))["result"]
                    self.assertTrue(body["isError"], body)
                    self.assertRegex(body["content"][0]["text"], r"There is no (transaction|account|category) with id")
                    self.assertNotIn(MARKER, body["content"][0]["text"])
        self.assertUntouched("MCP write tools")
        self.assertEqual(self.snapshot_a(), ours, "a refused write changed our own household")

    def test_no_tool_shows_the_other_household(self):
        for name, arguments in ARGUMENTS.items():
            if arguments is None:
                continue
            with self.subTest(tool=name):
                body = self.call(name, arguments)
                self.assertFalse(json.loads(body)["result"]["isError"], body)
                self.assertNotIn(MARKER, body)
        self.assertUntouched("MCP tools")

    def test_a_foreign_id_answers_like_a_missing_one(self):
        foreign = self.call("get_transaction", {"id": self.theirs["txn"].pk})
        missing_id = 10**9
        missing = self.call("get_transaction", {"id": missing_id})
        self.assertNotIn(MARKER, foreign)
        self.assertEqual(foreign.replace(str(self.theirs["txn"].pk), "N"), missing.replace(str(missing_id), "N"))

    def test_a_foreign_category_in_search(self):
        body = self.call("search_transactions", {"category_id": self.theirs["category"].pk})
        self.assertIn("no category with id", body)
        self.assertNotIn(MARKER, body)
