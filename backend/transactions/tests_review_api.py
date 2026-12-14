from datetime import date
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import override_settings
from households.testing import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Account, Loan
from budgets.models import Category

from .models import Transaction
from .tests_categorize import FakeGuesser
from .transfers import link_transfer

HISTORY = Transaction.CategorySource.HISTORY
AI = Transaction.CategorySource.AI


@override_settings(OPENAI_API_KEY="")
class ReviewApiTests(TestCase):
    """The Review page's endpoints - see openspec/specs/auto-categorization."""

    def setUp(self):
        self.client = APIClient()
        user = get_user_model().objects.create_user(username="budgeter", password="x")
        self.client.force_authenticate(user=user)
        self.checking = Account.objects.create(name="Checking", account_type="checking", starting_balance_cents=0)
        self.joint = Account.objects.create(name="Joint", account_type="checking", starting_balance_cents=0)
        self.savings = Account.objects.create(name="Savings", account_type="savings", starting_balance_cents=0)
        self.groceries = Category.objects.create(name="Groceries")
        self.household = Category.objects.create(name="Household")
        self.transport = Category.objects.create(name="Transport")

    def txn(self, payee, amount_cents=-1000, day=1, account=None, category=None, guessed=False):
        return Transaction.objects.create(
            account=account or self.checking,
            date=f"2026-10-{day:02d}",
            amount_cents=amount_cents,
            payee=payee,
            category=category,
            category_confirmed=not guessed,
            category_source=HISTORY if guessed else Transaction.CategorySource.MANUAL,
        )

    def groups(self):
        response = self.client.get(reverse("transaction-review-groups"))
        self.assertEqual(response.status_code, 200)
        return response.json()

    # --- review-groups ---

    def test_groups_split_by_payee_and_guess_ordered_by_count(self):
        # History: 7 of 8 Carrefour outflows were Groceries.
        for day in range(1, 8):
            self.txn("CARREFOUR MARKET 1234", day=day, category=self.groceries)
        self.txn("CARREFOUR MARKET 1234", day=8, category=self.household)
        for day in (10, 11, 12, 13):
            self.txn("NMBS 551", day=day, category=self.transport, guessed=True)
        for day, account in ((14, self.checking), (16, self.joint), (21, self.checking)):
            self.txn(f"Carrefour Market {day:04d}", day=day, account=account, category=self.groceries, guessed=True)
        self.txn("Carrefour Market 0001", day=22, category=self.household, guessed=True)

        groups = self.groups()["groups"]

        self.assertEqual([(g["count"], g["category"]) for g in groups], [
            (4, self.transport.id), (3, self.groceries.id), (1, self.household.id),
        ])
        carrefour = groups[1]
        self.assertEqual(carrefour["payee"], "Carrefour Market 0021")
        self.assertEqual(carrefour["direction"], "out")
        self.assertEqual(carrefour["source"], "history")
        self.assertEqual(carrefour["total_cents"], -3000)
        self.assertEqual((carrefour["date_from"], carrefour["date_to"]), ("2026-10-14", "2026-10-21"))
        self.assertEqual(carrefour["accounts"], ["Checking", "Joint"])
        self.assertEqual(carrefour["evidence"], {"matching": 7, "total": 8})
        self.assertEqual(len(carrefour["transactions"]), 3)
        self.assertEqual(
            set(carrefour["transactions"][0]),
            {"id", "date", "account", "account_id", "payee", "amount_cents", "notes"},
        )
        self.assertEqual(
            [t["account_id"] for t in carrefour["transactions"]],
            [self.checking.id, self.joint.id, self.checking.id],
        )
        self.assertEqual(groups[2]["evidence"], {"matching": 1, "total": 8})

    def test_ai_groups_come_after_history_groups_with_their_reason(self):
        self.txn("Carrefour", category=self.groceries)
        for day in (10, 11):
            self.txn("Carrefour", day=day, category=self.groceries, guessed=True)
        for day in range(12, 18):
            Transaction.objects.create(
                account=self.checking, date=f"2026-10-{day}", amount_cents=-4800, payee="Bistro Lumiere",
                category=self.household, category_confirmed=False, category_source=AI,
                category_reason="Restaurant name",
            )

        groups = self.groups()["groups"]

        self.assertEqual([(g["source"], g["count"]) for g in groups], [("history", 2), ("ai", 6)])
        self.assertIsNone(groups[0]["reason"])
        self.assertEqual(groups[1]["reason"], "Restaurant name")
        self.assertIsNone(groups[1]["evidence"])

    def test_ai_enabled_follows_the_guesser(self):
        self.assertFalse(self.groups()["ai_enabled"])
        with mock.patch("transactions.views.get_guesser", return_value=FakeGuesser()):
            self.assertTrue(self.groups()["ai_enabled"])

    def test_direction_splits_groups(self):
        self.txn("Carrefour", category=self.groceries, guessed=True)
        self.txn("Carrefour", amount_cents=500, category=self.groceries, guessed=True)

        self.assertEqual(sorted(g["direction"] for g in self.groups()["groups"]), ["in", "out"])

    def test_uncategorized_groups_are_listed_last_by_payee_and_direction(self):
        self.txn("Carrefour", category=self.groceries, guessed=True)
        Transaction.objects.create(
            account=self.checking, date="2026-10-07", amount_cents=-4800, payee="Bistro Lumiere",
            category=self.household, category_confirmed=False, category_source=AI, category_reason="Restaurant",
        )
        for day in (2, 3):
            self.txn("Delhaize 1234", day=day)
        self.txn("Delhaize 5678", day=4, account=self.joint)
        self.txn("DELHAIZE 9999", amount_cents=500, day=5)
        self.txn("Shell", day=6)

        groups = self.groups()["groups"]

        self.assertEqual([g["source"] for g in groups], ["history", "ai", "none", "none", "none"])
        self.assertEqual(
            [(g["payee"], g["count"]) for g in groups[2:]],
            [("Delhaize 5678", 3), ("Shell", 1), ("DELHAIZE 9999", 1)],
        )
        delhaize = groups[2]
        self.assertEqual(delhaize["direction"], "out")
        self.assertIsNone(delhaize["category"])
        self.assertIsNone(delhaize["evidence"])
        self.assertIsNone(delhaize["reason"])
        self.assertEqual(delhaize["total_cents"], -3000)
        self.assertEqual((delhaize["date_from"], delhaize["date_to"]), ("2026-10-02", "2026-10-04"))
        self.assertEqual(delhaize["accounts"], ["Checking", "Joint"])
        self.assertEqual(len(delhaize["transactions"]), 3)
        self.assertEqual(
            set(delhaize["transactions"][0]), {"id", "date", "account", "account_id", "payee", "amount_cents", "notes"}
        )
        self.assertEqual(groups[4]["direction"], "in")

    def test_confirmed_rows_are_not_listed(self):
        self.txn("Carrefour", category=self.groceries)
        shop = self.txn("Shop")

        groups = self.groups()["groups"]

        self.assertEqual(len(groups), 1)
        self.assertEqual((groups[0]["source"], groups[0]["category"]), ("none", None))
        self.assertEqual([t["id"] for t in groups[0]["transactions"]], [shop.id])

    def test_uncategorized_count_excludes_transfers(self):
        self.txn("Shop")
        self.txn("Bakery")
        transfer = self.txn("To savings")
        link_transfer(transfer, self.savings)  # also creates an uncategorized counterpart

        self.assertEqual(self.groups()["uncategorized_count"], 2)

    # --- review-count ---

    def test_review_count_matches_the_unconfirmed_rows(self):
        self.txn("Carrefour", category=self.groceries, guessed=True)
        self.txn("NMBS", category=self.transport, guessed=True)
        self.txn("Bakery", category=self.groceries)
        self.txn("Shop")

        response = self.client.get(reverse("transaction-review-count"))
        self.assertEqual(response.json(), {"count": 3})

    def test_review_count_with_only_uncategorized_rows(self):
        self.txn("Shop")
        self.txn("Bakery")

        response = self.client.get(reverse("transaction-review-count"))
        self.assertEqual(response.json(), {"count": 2})

    # --- confirm-categories ---

    def confirm(self, data):
        return self.client.post(reverse("transaction-confirm-categories"), data, format="json")

    def test_confirm_without_category_only_confirms_guesses_among_the_ids(self):
        guess = self.txn("Carrefour", category=self.groceries, guessed=True)
        other_guess = self.txn("NMBS", category=self.transport, guessed=True)
        already = self.txn("Bakery", category=self.groceries)
        empty = self.txn("Shop")

        response = self.confirm({"ids": [guess.id, already.id, empty.id]})

        self.assertEqual(response.json(), {"confirmed_count": 1})
        guess.refresh_from_db()
        other_guess.refresh_from_db()
        self.assertTrue(guess.category_confirmed)
        self.assertEqual(guess.category_source, "history")
        self.assertFalse(other_guess.category_confirmed)

    def test_confirm_with_a_category_sets_and_confirms_it(self):
        a = self.txn("Carrefour", category=self.groceries, guessed=True)
        b = self.txn("Carrefour", day=2, category=self.groceries, guessed=True)
        untouched = self.txn("Carrefour", day=3, category=self.groceries, guessed=True)

        response = self.confirm({"ids": [a.id, b.id], "category": self.household.id})

        self.assertEqual(response.json(), {"confirmed_count": 2})
        for txn in (a, b):
            txn.refresh_from_db()
            self.assertEqual(txn.category, self.household)
            self.assertTrue(txn.category_confirmed)
            self.assertEqual(txn.category_source, "manual")
        untouched.refresh_from_db()
        self.assertFalse(untouched.category_confirmed)

    def test_confirm_with_a_category_categorizes_uncategorized_rows(self):
        rows = [self.txn("Delhaize", day=day) for day in (1, 2)]

        response = self.confirm({"ids": [r.id for r in rows], "category": self.groceries.id})

        self.assertEqual(response.json(), {"confirmed_count": 2})
        for txn in rows:
            txn.refresh_from_db()
            self.assertEqual((txn.category, txn.category_confirmed), (self.groceries, True))
            self.assertEqual(txn.category_source, "manual")

    def test_confirm_with_the_guessed_category_keeps_the_source(self):
        guess = self.txn("Carrefour", category=self.groceries, guessed=True)

        self.confirm({"ids": [guess.id], "category": self.groceries.id})

        guess.refresh_from_db()
        self.assertTrue(guess.category_confirmed)
        self.assertEqual(guess.category_source, "history")

    def test_confirming_an_ai_guess_keeps_its_reason_and_correcting_it_clears_it(self):
        kept, corrected = (
            Transaction.objects.create(
                account=self.checking, date="2026-10-02", amount_cents=-4800, payee=payee,
                category=self.household, category_confirmed=False, category_source=AI, category_reason="Shop",
            )
            for payee in ("Bistro", "Other")
        )
        self.confirm({"ids": [kept.id]})
        self.confirm({"ids": [corrected.id], "category": self.groceries.id})

        kept.refresh_from_db()
        corrected.refresh_from_db()
        self.assertEqual((kept.category_source, kept.category_reason), ("ai", "Shop"))
        self.assertEqual((corrected.category_source, corrected.category_reason), ("manual", ""))

    def test_confirm_rejects_bad_input(self):
        self.assertEqual(self.confirm({}).status_code, 400)
        self.assertEqual(self.confirm({"ids": "1,2"}).status_code, 400)
        self.assertEqual(self.confirm({"ids": [1], "category": 99999}).status_code, 400)

    # --- categorize ---

    def test_categorize_backfills_across_accounts(self):
        # 25 of 40 uncategorized rows have a payee with confirmed history.
        self.txn("Carrefour", category=self.groceries)
        self.txn("NMBS", category=self.transport)
        for i in range(25):
            self.txn("Carrefour" if i % 2 else "NMBS", day=10, account=self.joint if i % 3 else self.checking)
        for i in range(15):
            self.txn(f"Unknown shop {chr(97 + i)}", day=11)
        guessed = self.txn("Carrefour", day=12, category=self.household, guessed=True)
        transfer = self.txn("Carrefour", day=13)
        link_transfer(transfer, self.savings)

        response = self.client.post(reverse("transaction-categorize"), {}, format="json")

        # The transfer's created counterpart is excluded; the guessed row
        # and the transfer keep what they had.
        body = response.json()
        self.assertEqual((body["categorized_count"], body["attempted_count"]), (25, 40))
        self.assertEqual(body["categorized_by_source"], {"history": 25, "ai": 0})
        self.assertEqual(body["ai"], {"status": "off", "declined_count": 0})
        guessed.refresh_from_db()
        transfer.refresh_from_db()
        self.assertEqual(guessed.category, self.household)
        self.assertIsNone(transfer.category)

    def test_categorize_can_be_limited_to_one_account(self):
        self.txn("Carrefour", category=self.groceries)
        self.txn("Carrefour", day=10, account=self.joint)
        self.txn("Carrefour", day=11)

        response = self.client.post(reverse("transaction-categorize"), {"account": self.joint.id}, format="json")

        self.assertEqual((response.json()["categorized_count"], response.json()["attempted_count"]), (1, 1))

    def backfill_40(self, guesser):
        """40 uncategorized rows: 25 with history, 15 new payees."""
        self.txn("Carrefour", category=self.groceries)
        for i in range(25):
            self.txn("Carrefour", day=10)
        for i in range(15):
            self.txn(f"Unknown shop {chr(97 + i)}", day=11)
        with mock.patch("transactions.categorize.get_guesser", return_value=guesser):
            return self.client.post(reverse("transaction-categorize"), {}, format="json").json()

    def test_backfill_with_ai(self):
        # The model guesses 10 of the 15 new payees and declines 5.
        answers = {f"Unknown shop {chr(97 + i)}": (self.household, "Shop") if i < 10 else None for i in range(15)}

        body = self.backfill_40(FakeGuesser(answers))

        self.assertEqual((body["categorized_count"], body["attempted_count"]), (35, 40))
        self.assertEqual(body["categorized_by_source"], {"history": 25, "ai": 10})
        self.assertEqual(body["ai"], {"status": "ok", "declined_count": 5})
        groups = self.groups()["groups"]
        self.assertEqual([g["source"] for g in groups], ["history"] + ["ai"] * 10 + ["none"] * 5)

    def test_backfill_reports_a_rejected_key(self):
        body = self.backfill_40(FakeGuesser(status="key_rejected"))

        self.assertEqual(body["categorized_by_source"], {"history": 25, "ai": 0})
        self.assertEqual(body["ai"]["status"], "key_rejected")

    def test_categorize_rejects_an_unknown_account(self):
        response = self.client.post(reverse("transaction-categorize"), {"account": 99999}, format="json")
        self.assertEqual(response.status_code, 400)

    # --- serializer fields ---

    def test_list_includes_the_confirmation_fields(self):
        self.txn("Carrefour", category=self.groceries, guessed=True)

        row = self.client.get(reverse("transaction-list")).json()[0]
        self.assertEqual((row["category_confirmed"], row["category_source"]), (False, "history"))

    # --- transfer-many ---

    def transfer_many(self, ids, account):
        return self.client.post(
            reverse("transaction-transfer-many"), {"ids": ids, "account": account.id}, format="json"
        )

    def test_transfer_many_links_every_row_oldest_first(self):
        a = self.txn("KBC SPAARREKENING", amount_cents=-20000, day=3)
        b = self.txn("KBC SPAARREKENING", amount_cents=-20000, day=4)
        c = self.txn("KBC SPAARREKENING", amount_cents=-20000, day=20)
        # One +200.00 in Savings sits between the first two: only the
        # oldest row may claim it, the next takes the other match.
        first = self.txn("From checking", amount_cents=20000, day=4, account=self.savings)
        second = self.txn("From checking", amount_cents=20000, day=6, account=self.savings)

        response = self.transfer_many([c.id, b.id, a.id], self.savings)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"linked_count": 3})
        for txn in (a, b, c):
            txn.refresh_from_db()
        self.assertEqual((a.transfer_counterpart_id, b.transfer_counterpart_id), (first.id, second.id))
        self.assertTrue(c.transfer_counterpart.created_by_transfer)
        self.assertEqual(c.transfer_counterpart.account, self.savings)

    def test_transfer_many_is_all_or_nothing(self):
        mine = self.txn("Move", amount_cents=-5000, day=3)
        theirs = self.txn("Move", amount_cents=-5000, day=4, account=self.savings)

        response = self.transfer_many([mine.id, theirs.id], self.savings)

        self.assertEqual(response.status_code, 400)
        self.assertIn("different account", str(response.json()["account"]))
        self.assertFalse(Transaction.objects.filter(transfer_counterpart__isnull=False).exists())
        self.assertEqual(Transaction.objects.count(), 2)

    def test_transfer_many_rejects_a_loan_paid_from_a_rows_account(self):
        house = Account.objects.create(name="Mortgage", account_type="loan", starting_balance_cents=0)
        Loan.objects.create(
            account=house, principal_cents=9000000, annual_rate=Decimal("2.0"), term_months=240,
            first_payment_date=date(2026, 1, 1), paid_from=self.checking, setup_date=date(2026, 1, 1),
        )
        row = self.txn("Mortgage", amount_cents=-80000, day=3)

        response = self.transfer_many([row.id], house)

        self.assertEqual(response.status_code, 400)
        row.refresh_from_db()
        self.assertIsNone(row.transfer_counterpart_id)

    def test_transfer_many_rejects_bad_input(self):
        row = self.txn("Move", amount_cents=-5000)
        url = reverse("transaction-transfer-many")
        self.assertEqual(self.client.post(url, {"ids": [], "account": self.savings.id}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"ids": ["x"], "account": self.savings.id}, format="json").status_code, 400)
        self.assertEqual(self.client.post(url, {"ids": [row.id], "account": 999999}, format="json").status_code, 400)
        self.assertEqual(self.transfer_many([row.id, 999999], self.savings).status_code, 400)

    def test_a_linked_counterpart_leaves_review(self):
        mine = self.txn("Move", amount_cents=-20000, day=3)
        self.txn("Move in", amount_cents=20000, day=4, account=self.savings)
        self.assertEqual(self.client.get(reverse("transaction-review-count")).json()["count"], 2)

        self.assertEqual(self.transfer_many([mine.id], self.savings).status_code, 200)

        self.assertEqual(self.groups()["groups"], [])
        self.assertEqual(self.client.get(reverse("transaction-review-count")).json()["count"], 0)
