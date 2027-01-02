import zipfile
from datetime import date

from django.test import SimpleTestCase

from .reader import ExportError, read_export
from .testing import ActualFile

BEFORE = date(2026, 10, 1)


class ReaderTests(SimpleTestCase):
    def setUp(self):
        self.actual = ActualFile(self)
        self.bank = self.actual.account("Bank")
        self.food = self.actual.category("Groceries")

    def read(self):
        return read_export(self.actual.save(), BEFORE)

    def test_reads_rows_before_the_date_oldest_first(self):
        self.actual.row(self.bank, 20261001, -300)
        self.actual.row(self.bank, 20260930, -200, "Baker", self.food, notes="bread")
        self.actual.row(self.bank, 20260101, -100)
        rows = self.read().rows
        self.assertEqual([r.cents for r in rows], [-100, -200])
        self.assertEqual(
            (rows[1].date, rows[1].payee, rows[1].category, rows[1].notes),
            (date(2026, 9, 30), "Baker", self.food, "bread"),
        )

    def test_leaves_out_deleted_rows_and_parts_of_deleted_splits(self):
        self.actual.row(self.bank, 20260101, -100, tombstone=1)
        parent, _ = self.actual.split(self.bank, 20260101, -300, [(-100, self.food), (-200, None)])
        self.actual.db.execute("UPDATE transactions SET tombstone = 1 WHERE id = ?", [parent])
        self.assertEqual(self.read().rows, [])

    def test_follows_merged_payees_and_categories(self):
        self.actual.row(self.bank, 20260101, -100, "Bakr", self.actual.category("Bread"))
        self.actual.payee("Baker")
        self.actual.db.execute("UPDATE payee_mapping SET targetId = 'Baker' WHERE id = 'Bakr'")
        self.actual.db.execute("UPDATE category_mapping SET transferId = 'groceries' WHERE id = 'bread'")
        [row] = self.read().rows
        self.assertEqual((row.payee, row.category), ("Baker", self.food))

    def test_recognises_starting_balances_by_flag_payee_or_category(self):
        opening = self.actual.category("Starting Balances", "Income", income=True)
        self.actual.row(self.bank, 20260101, 1, starting_balance_flag=1)
        self.actual.row(self.bank, 20260101, 2, "Starting Balance")
        self.actual.row(self.bank, 20260101, 3, None, opening)
        self.actual.row(self.bank, 20260101, 4)
        rows = self.read().rows
        self.assertEqual([r.opening for r in rows], [True, True, True, False])
        self.assertIsNone(rows[2].category)

    def test_reads_splits_with_their_parts_and_transfers_with_their_other_side(self):
        savings = self.actual.account("Savings")
        self.actual.split(self.bank, 20260101, -300, [(-100, self.food), (-200, None)])
        out, into = self.actual.transfer(self.bank, savings, 20260102, 500)
        split, sent, received = self.read().rows
        self.assertEqual([(p.cents, p.category) for p in split.parts], [(-100, self.food), (-200, None)])
        self.assertEqual((sent.id, sent.transfer, sent.transfer_account), (out, into, savings))
        self.assertEqual(received.transfer, out)

    def test_refuses_an_unknown_layout_and_other_files(self):
        self.actual.db.execute("ALTER TABLE transactions DROP COLUMN transferred_id")
        with self.assertRaisesMessage(ExportError, "transactions.transferred_id"):
            self.read()
        empty = self.actual.folder / "empty.zip"
        zipfile.ZipFile(empty, "w").close()
        for path in (empty, self.actual.folder / "db.sqlite", self.actual.folder / "missing.zip"):
            with self.subTest(path.name), self.assertRaises(ExportError):
                read_export(path, BEFORE)
