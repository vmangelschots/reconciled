"""The write tools: add, categorize, split and unsplit transactions. Only read
& write tokens see them, and each call is one atomic block (server.py), so a
ToolError anywhere leaves nothing changed. They call the same services the
ledger does, so the app's rules apply unchanged. See openspec/specs/mcp-server."""

from accounts.models import Account
from budgets.models import Category
from budgets.tabs import TAB_GROUP_ERROR
from transactions.categorize import assign_category, category_fields
from transactions.models import Transaction
from transactions.splits import SplitError, SplitLine, save_split, unsplit
from transactions.transfers import TransferError, link_transfer, no_category_message, takes_no_category

from ..registry import Arg, ToolError, tool
from .reference import _detail, _ledger

MAX_CATEGORIZE = 100
PAYEE_MAX = Transaction._meta.get_field("payee").max_length

CONFIRMED = Arg(
    "confirmed",
    "boolean",
    "true makes the category final, as if the user picked it. Defaults to false: the category is a guess the "
    "user reviews on the Review page. Only pass true when the user asked for the category to be final.",
)
REASON = Arg(
    "reason",
    "string",
    "For an unconfirmed category: a short reason the user sees when reviewing it, e.g. \"Payee is a bakery\".",
)
CATEGORY = Arg("category_id", "integer", "The category (an id from list_categories). Not a tab group.")
TRANSFER = Arg(
    "transfer_account_id",
    "integer",
    "Make it a transfer to or from this account instead of giving it a category (an id from list_accounts). "
    "The other side is matched to an existing transaction in that account or created.",
)


def _category(category_id, where=""):
    if category_id is None:
        return None
    category = Category.objects.filter(pk=category_id).first()
    if category is None:
        raise ToolError(f"{where}There is no category with id {category_id}. list_categories gives the ids.")
    if category.is_tab_group:
        raise ToolError(f"{where}{TAB_GROUP_ERROR}")
    return category


def _account(account_id, where=""):
    if account_id is None:
        return None
    account = Account.objects.visible().filter(pk=account_id).first()
    if account is None:
        raise ToolError(f"{where}There is no account with id {account_id}. list_accounts gives the ids.")
    return account


def _target(category_id, transfer_account_id, where=""):
    """The category or transfer account asked for, never both."""
    if category_id is not None and transfer_account_id is not None:
        raise ToolError(f"{where}Give a category_id or a transfer_account_id, not both.")
    return _category(category_id, where), _account(transfer_account_id, where)


def _transaction(transaction_id):
    txn = _ledger().filter(pk=transaction_id).first()
    if txn is None:
        raise ToolError(f"There is no transaction with id {transaction_id}.")
    return txn


def _reread(pk):
    return _detail(_ledger().get(pk=pk))


def _split_message(error):
    return f"parts[{error.line}]: {error}" if error.line is not None else str(error)


@tool(
    "add_transaction",
    "Add a transaction",
    """
    Add a transaction to an open account, as the ledger's add form does. amount is negative for money going out
    ("-12.40") and positive for money coming in. Give a category_id, a transfer_account_id, or neither to leave it
    uncategorized. Returns the new transaction as get_transaction does. There is no undo through these tools, so
    if a call may have failed after reaching the app, search_transactions first rather than adding it again.
    """,
    [
        Arg("account_id", "integer", "The account (an id from list_accounts).", required=True),
        Arg("date", "date", "The date, YYYY-MM-DD.", required=True),
        Arg("amount", "amount", "The amount, negative for money going out, e.g. \"-12.40\".", required=True),
        Arg("payee", "string", "Who was paid or who paid, e.g. \"Bakery Dumont\".", required=True),
        Arg("notes", "string", "Optional notes."),
        CATEGORY,
        TRANSFER,
        CONFIRMED,
        REASON,
    ],
    writes=True,
)
def add_transaction(
    account_id,
    date,
    amount,
    payee,
    notes=None,
    category_id=None,
    transfer_account_id=None,
    confirmed=False,
    reason=None,
):
    account = _account(account_id)
    if account.archived:
        raise ToolError("Archived accounts can't get new transactions.")
    if amount == 0:
        raise ToolError("amount must not be zero.")
    payee = payee.strip()
    if not payee:
        raise ToolError("payee is required.")
    if len(payee) > PAYEE_MAX:
        raise ToolError(f"payee can be at most {PAYEE_MAX} characters.")
    category, transfer_account = _target(category_id, transfer_account_id)
    txn = Transaction.objects.create(
        account=account,
        date=date,
        amount_cents=amount,
        payee=payee,
        notes=notes or "",
        **category_fields(category, confirmed=confirmed, reason=reason),
    )
    if transfer_account is not None:
        try:
            link_transfer(txn, transfer_account)
        except TransferError as e:
            raise ToolError(str(e)) from None
    return _reread(txn.pk)


@tool(
    "categorize_transactions",
    "Categorize transactions",
    f"""
    Give up to {MAX_CATEGORIZE} transactions the same category, or make each a transfer to the same account. Give
    exactly one of category_id and transfer_account_id. A split transaction has no category of its own: categorize
    its parts by their own ids (from get_transaction), or unsplit it. Giving a transfer between budget accounts a
    category unlinks it, as in the ledger; an external transfer (to or from an investment, property or loan account)
    keeps its link and takes a category on its budget-account side only. Value adjustments can't be categorized. All or nothing: if one id is refused, none changes.
    Returns the transactions as get_transaction does.
    """,
    [
        Arg(
            "transaction_ids",
            "integer_list",
            "Transactions or split parts to categorize (ids from search_transactions or get_transaction).",
            required=True,
            max_items=MAX_CATEGORIZE,
        ),
        CATEGORY,
        TRANSFER,
        CONFIRMED,
        REASON,
    ],
    writes=True,
    destructive=True,
    idempotent=True,
)
def categorize_transactions(transaction_ids, category_id=None, transfer_account_id=None, confirmed=False, reason=None):
    ids = list(dict.fromkeys(transaction_ids))
    if not ids:
        raise ToolError("transaction_ids needs at least one id.")
    if category_id is None and transfer_account_id is None:
        raise ToolError("Give a category_id or a transfer_account_id.")
    category, transfer_account = _target(category_id, transfer_account_id)

    # Check every id before changing any.
    found = {t.pk: t for t in _ledger().filter(pk__in=ids)}
    for pk in ids:
        txn = found.get(pk)
        if txn is None:
            raise ToolError(f"There is no transaction with id {pk}. Nothing was changed.")
        if txn.is_adjustment:
            raise ToolError(f"Transaction {pk} is a value adjustment, which can't be categorized. Nothing was changed.")
        if txn.parts.all():
            raise ToolError(
                f"Transaction {pk} is split. Categorize its parts (ids from get_transaction) or unsplit it. "
                "Nothing was changed."
            )
        if category is not None and transfer_account is None and takes_no_category(txn):
            raise ToolError(f"Transaction {pk}: {no_category_message(txn)} Nothing was changed.")

    for pk in ids:
        if transfer_account is not None:
            try:
                link_transfer(found[pk], transfer_account)
            except TransferError as e:
                raise ToolError(f"Transaction {pk}: {e} Nothing was changed.") from None
        else:
            assign_category(found[pk], category, confirmed=confirmed, reason=reason)
    return {"transactions": [_reread(pk) for pk in ids]}


@tool(
    "split_transaction",
    "Split a transaction",
    """
    Split a transaction into two or more parts, or replace the parts of one that is already split. Each part has an
    amount with the transaction's sign, and optionally a category_id or a transfer_account_id, and notes. The parts
    must add up exactly to the transaction's amount. Transfers, value adjustments and parts can't be split.
    confirmed and reason apply to every part's category. Returns the transaction with its parts.
    """,
    [
        Arg("id", "integer", "The transaction to split.", required=True),
        Arg(
            "parts",
            "parts",
            "The parts: [{\"amount\": \"-60.00\", \"category_id\": 3}, {\"amount\": \"-25.00\", \"notes\": \"soap\"}].",
            required=True,
        ),
        CONFIRMED,
        REASON,
    ],
    writes=True,
    destructive=True,
    idempotent=True,
)
def split_transaction(id, parts, confirmed=False, reason=None):
    txn = _transaction(id)
    if txn.is_adjustment:
        raise ToolError("A value adjustment can't be split.")
    lines = []
    for index, part in enumerate(parts):
        category, transfer_account = _target(part["category_id"], part["transfer_account_id"], f"parts[{index}]: ")
        lines.append(
            SplitLine(
                amount_cents=part["amount"],
                category=category,
                transfer_account=transfer_account,
                notes=part["notes"],
                confirmed=confirmed,
                reason=reason or "",
            )
        )
    try:
        save_split(txn, lines)
    except SplitError as e:
        raise ToolError(_split_message(e)) from None
    return _reread(txn.pk)


@tool(
    "unsplit_transaction",
    "Unsplit a transaction",
    """
    Undo a split: remove the transaction's parts and give it the category_id or transfer_account_id to keep, or
    leave it uncategorized when neither is given. Returns the transaction.
    """,
    [
        Arg("id", "integer", "The split transaction.", required=True),
        CATEGORY,
        TRANSFER,
        CONFIRMED,
        REASON,
    ],
    writes=True,
    destructive=True,
)
def unsplit_transaction(id, category_id=None, transfer_account_id=None, confirmed=False, reason=None):
    txn = _transaction(id)
    category, transfer_account = _target(category_id, transfer_account_id)
    try:
        unsplit(txn, category=category, transfer_account=transfer_account, confirmed=confirmed, reason=reason or "")
    except (SplitError, TransferError) as e:
        raise ToolError(str(e)) from None
    return _reread(txn.pk)
