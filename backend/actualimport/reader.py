"""Reads an Actual Budget export: a zip with a SQLite file, db.sqlite. See
design.md of the import-actual-budget change, decision 5.

Nothing here knows about Reconciled. Amounts are integer cents, as in Actual.
"""

import shutil
import sqlite3
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

DATABASE = "db.sqlite"
OPENING_PAYEE = "Starting Balance"
OPENING_CATEGORY = "Starting Balances"

# What the import reads. Anything missing means a layout it wasn't checked with.
LAYOUT = {
    "accounts": {"id", "name", "offbudget", "closed", "tombstone"},
    "transactions": {
        "id", "isParent", "isChild", "parent_id", "acct", "category", "amount", "description", "notes", "date",
        "starting_balance_flag", "transferred_id", "sort_order", "tombstone",
    },  # fmt: skip
    "payees": {"id", "name", "transfer_acct"},
    "payee_mapping": {"id", "targetId"},
    "categories": {"id", "name", "cat_group"},
    "category_mapping": {"id", "transferId"},
    "category_groups": {"id", "name", "is_income"},
}


class ExportError(Exception):
    """The file isn't an export this import can read."""


@dataclass
class ActualAccount:
    id: str
    name: str
    off_budget: bool
    closed: bool


@dataclass
class ActualCategory:
    id: str
    name: str
    group: str
    is_income: bool


@dataclass
class Row:
    id: str
    account: str
    date: date
    cents: int
    payee: str = ""
    category: str | None = None
    notes: str = ""
    # The other side of a transfer, and its account.
    transfer: str | None = None
    transfer_account: str | None = None
    # Actual's own "Starting Balance" row.
    opening: bool = False
    is_split: bool = False
    parts: list["Row"] = field(default_factory=list)


@dataclass
class Export:
    accounts: dict[str, ActualAccount]
    categories: dict[str, ActualCategory]
    # Oldest first; a split holds its parts, which aren't listed themselves.
    rows: list[Row]

    def balance(self, account_id):
        return sum(r.cents for r in self.rows if r.account == account_id)


def read_export(path, before):
    """The export's accounts and categories, and its rows dated before `before`."""
    try:
        with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as folder:
            names = [n for n in archive.namelist() if n.rsplit("/", 1)[-1] == DATABASE]
            if len(names) != 1:
                raise ExportError(f"There's no {DATABASE} in {path}.")
            target = Path(folder) / DATABASE
            with archive.open(names[0]) as source, target.open("wb") as copy:
                shutil.copyfileobj(source, copy)
            connection = sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True)
            try:
                connection.row_factory = sqlite3.Row
                _check_layout(connection)
                return _read(connection, before)
            finally:
                connection.close()
    except FileNotFoundError as e:
        raise ExportError(f"There's no file {path}.") from e
    except (zipfile.BadZipFile, sqlite3.DatabaseError) as e:
        raise ExportError(f"{path} isn't an Actual export: {e}") from e


def _check_layout(connection):
    missing = []
    for table, columns in LAYOUT.items():
        found = {r["name"] for r in connection.execute(f"PRAGMA table_info({table})")}
        missing += [f"{table}.{column}" for column in sorted(columns - found)]
    if missing:
        raise ExportError(f"This export has another layout than expected. Missing: {', '.join(missing)}.")


def _read(connection, before):
    accounts = {
        r["id"]: ActualAccount(r["id"], r["name"], bool(r["offbudget"]), bool(r["closed"]))
        for r in connection.execute("SELECT * FROM accounts WHERE COALESCE(tombstone, 0) = 0 ORDER BY offbudget, name")
    }
    categories = {
        r["id"]: ActualCategory(r["id"], r["name"], r["group_name"], bool(r["is_income"]))
        for r in connection.execute(
            "SELECT c.id, c.name, g.name AS group_name, g.is_income FROM categories c"
            " JOIN category_groups g ON g.id = c.cat_group ORDER BY g.name, c.name"
        )
    }

    rows, parts = {}, []
    found = connection.execute(
        "SELECT t.*, p.name AS payee_name, p.transfer_acct,"
        " COALESCE(cm.transferId, t.category) AS category_id"
        " FROM transactions t"
        " LEFT JOIN payee_mapping pm ON pm.id = t.description"
        " LEFT JOIN payees p ON p.id = COALESCE(pm.targetId, t.description)"
        " LEFT JOIN category_mapping cm ON cm.id = t.category"
        " WHERE COALESCE(t.tombstone, 0) = 0 AND t.date < ?"
        " ORDER BY t.date, t.sort_order, t.id",
        [int(before.strftime("%Y%m%d"))],
    )
    for r in found:
        # A deleted account's rows are gone in Actual too.
        if r["acct"] not in accounts:
            continue
        category = r["category_id"]
        if category is not None and category not in categories:
            raise ExportError(f"Transaction {r['id']} has an unknown category.")
        opening = not r["transferred_id"] and (
            bool(r["starting_balance_flag"])
            or r["payee_name"] == OPENING_PAYEE
            or (category is not None and categories[category].name == OPENING_CATEGORY)
        )
        day = str(r["date"])
        row = Row(
            id=r["id"],
            account=r["acct"],
            date=date(int(day[:4]), int(day[4:6]), int(day[6:])),
            cents=r["amount"] or 0,
            payee=(r["payee_name"] or "").strip(),
            category=None if opening or r["isParent"] else category,
            notes=r["notes"] or "",
            transfer=r["transferred_id"],
            transfer_account=r["transfer_acct"],
            opening=opening,
            is_split=bool(r["isParent"]),
        )
        if r["isChild"]:
            parts.append((r["parent_id"], row))
        else:
            rows[row.id] = row
    for parent_id, part in parts:
        # A part left behind by a deleted split is gone in Actual too.
        if parent_id in rows:
            rows[parent_id].parts.append(part)
    return Export(accounts, categories, list(rows.values()))
