"""Builds a small, made-up Actual export for the tests."""

import sqlite3
import tempfile
import zipfile
from pathlib import Path

SCHEMA = """
CREATE TABLE accounts (id TEXT, name TEXT, offbudget INTEGER, closed INTEGER, tombstone INTEGER);
CREATE TABLE transactions (id TEXT, isParent INTEGER, isChild INTEGER, parent_id TEXT, acct TEXT, category TEXT,
    amount INTEGER, description TEXT, notes TEXT, date INTEGER, starting_balance_flag INTEGER, transferred_id TEXT,
    sort_order REAL, tombstone INTEGER);
CREATE TABLE payees (id TEXT, name TEXT, transfer_acct TEXT);
CREATE TABLE payee_mapping (id TEXT, targetId TEXT);
CREATE TABLE categories (id TEXT, name TEXT, cat_group TEXT);
CREATE TABLE category_mapping (id TEXT, transferId TEXT);
CREATE TABLE category_groups (id TEXT, name TEXT, is_income INTEGER);
"""


class ActualFile:
    """Ids are the names given, in lower case for accounts and categories."""

    def __init__(self, test):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = sqlite3.connect(self.folder / "db.sqlite")
        test.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        self.count = 0
        self.groups = set()
        self.payees = set()

    def insert(self, table, **values):
        columns = ", ".join(values)
        marks = ", ".join("?" * len(values))
        self.db.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", list(values.values()))

    def account(self, name, off_budget=False, closed=False):
        self.insert("accounts", id=name.lower(), name=name, offbudget=off_budget, closed=closed, tombstone=0)
        self.insert("payees", id=f"to-{name.lower()}", name="", transfer_acct=name.lower())
        self.insert("payee_mapping", id=f"to-{name.lower()}", targetId=f"to-{name.lower()}")
        return name.lower()

    def category(self, name, group="Food", income=False):
        if group not in self.groups:
            self.groups.add(group)
            self.insert("category_groups", id=group, name=group, is_income=income)
        self.insert("categories", id=name.lower(), name=name, cat_group=group)
        self.insert("category_mapping", id=name.lower(), transferId=name.lower())
        return name.lower()

    def payee(self, name):
        if name not in self.payees:
            self.payees.add(name)
            self.insert("payees", id=name, name=name)
            self.insert("payee_mapping", id=name, targetId=name)
        return name

    def row(self, account, day, cents, payee="Shop", category=None, **extra):
        """`day` is yyyymmdd. Returns the row's id."""
        self.count += 1
        values = {
            "id": f"t{self.count}",
            "acct": account,
            "date": day,
            "amount": cents,
            "description": self.payee(payee) if payee else None,
            "category": category,
            "sort_order": self.count,
            "tombstone": 0,
            "isParent": 0,
            "isChild": 0,
            **extra,
        }
        self.insert("transactions", **values)
        return values["id"]

    def opening(self, account, day, cents):
        return self.row(account, day, cents, "Starting Balance")

    def transfer(self, source, target, day, cents, category=None, target_day=None):
        """Moves `cents` from `source` to `target`. Returns both ids."""
        out = self.row(source, day, -cents, None, category, description=f"to-{target}")
        into = self.row(target, target_day or day, cents, None, description=f"to-{source}", transferred_id=out)
        self.db.execute("UPDATE transactions SET transferred_id = ? WHERE id = ?", [into, out])
        return out, into

    def split(self, account, day, cents, parts, payee="Shop"):
        """`parts` are (cents, category) pairs. Returns the split's id and its parts' ids."""
        parent = self.row(account, day, cents, payee, isParent=1)
        return parent, [
            self.row(account, day, part, payee, category, isChild=1, parent_id=parent) for part, category in parts
        ]

    def save(self):
        self.db.commit()
        path = self.folder / "export.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.write(self.folder / "db.sqlite", "db.sqlite")
        return path
