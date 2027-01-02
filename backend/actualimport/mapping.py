"""The mapping file: which Actual account and category becomes which one in
Reconciled. See design.md of the import-actual-budget change, decision 4."""

from dataclasses import dataclass, field
from datetime import date

from accounts.models import VALUED_TYPES, Account, Loan
from budgets.envelopes import is_income
from budgets.models import Category

ACTIONS = ("use", "create", "skip")


class MappingError(Exception):
    """Everything wrong with a mapping, one line each."""

    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass
class NewAccount:
    name: str
    account_type: str


@dataclass
class NewCategory:
    name: str
    parent: str | None
    income: bool


@dataclass
class LoanHistory:
    """How a loan's schedule takes over from Actual's balances: see design.md,
    decision 4c."""

    loan: Loan
    start: date
    # (date, balance_cents, payment_cents or None)
    corrections: list = field(default_factory=list)
    # {installment number: the day of its payment in Actual}
    links: dict = field(default_factory=dict)


@dataclass
class Mapping:
    """By Actual id: an existing object, what to create, or None to skip."""

    accounts: dict
    categories: dict
    # By Actual account id, for loans posted from their schedule.
    loans: dict = field(default_factory=dict)

    def is_valued(self, account_id):
        target = self.accounts[account_id]
        return target is not None and target.account_type in VALUED_TYPES


def used_categories(export):
    """Actual ids of the categories the export's rows have."""
    leaves = [leaf for row in export.rows for leaf in (row.parts if row.is_split else [row])]
    used = {leaf.category for leaf in leaves if leaf.cents and leaf.category}
    return [c for c in export.categories.values() if c.id in used]


def _label(category):
    return f"{category.parent.name}: {category.name}" if category.parent_id else category.name


def _targets():
    """Categories a row may get: no tab groups and no tabs."""
    return [c for c in Category.objects.select_related("parent") if not c.is_tab_group and not c.is_tab]


def suggest(export):
    """The first version of the file, to edit."""
    accounts = list(Account.objects.visible())
    categories = _targets()
    return {
        "accounts": {a.id: _suggest_account(a, export, accounts) for a in export.accounts.values()},
        "categories": {c.id: _suggest_category(c, categories) for c in used_categories(export)},
        # For looking up ids while editing; not read back.
        "in_reconciled": {
            "accounts": {a.pk: f"{a.name} ({a.account_type})" for a in accounts},
            "categories": {c.pk: _label(c) for c in sorted(categories, key=lambda c: _label(c).lower())},
        },
    }


def _suggest_account(actual, export, accounts):
    entry = {"name": actual.name, "balance": f"{export.balance(actual.id) / 100:.2f}"}
    same = [a for a in accounts if a.name.casefold() == actual.name.casefold()]
    if len(same) == 1:
        return {**entry, "use": same[0].pk}
    # Actual doesn't say whether an off-budget account is a house or a loan.
    account_type = None if actual.off_budget else Account.AccountType.CHECKING.value
    return {**entry, "create": {"name": actual.name, "type": account_type}}


def _suggest_category(actual, categories):
    entry = {"name": f"{actual.group}: {actual.name}"}
    same = [c for c in categories if c.name.casefold() == actual.name.casefold() and is_income(c) == actual.is_income]
    in_group = [c for c in same if c.parent_id and c.parent.name.casefold() == actual.group.casefold()]
    for found in (in_group, same):
        if len(found) == 1:
            return {**entry, "use": found[0].pk}
    return {**entry, "create": {"name": actual.name, "parent": actual.group, "income": actual.is_income}}


def read_mapping(data, export):
    """Checks the edited file against the export and the household. Raises
    MappingError with every problem found."""
    problems = []
    if not isinstance(data, dict):
        raise MappingError(["The mapping isn't a JSON object."])
    accounts = _read_section(
        data, "accounts", export.accounts.values(), {a.pk: a for a in Account.objects.visible()}, _new_account, problems
    )
    categories = _read_section(
        data, "categories", used_categories(export), {c.pk: c for c in _targets()}, _new_category, problems
    )
    loans = _read_loans(data, accounts, export, problems)
    seen = {}
    for actual_id, target in accounts.items():
        if isinstance(target, Account):
            if target.pk in seen:
                problems.append(f"accounts: {seen[target.pk]} and {export.accounts[actual_id].name} use the same account.")
            seen[target.pk] = export.accounts[actual_id].name
    if problems:
        raise MappingError(problems)
    return Mapping(accounts, categories, loans)


def _read_loans(data, accounts, export, problems):
    result = {}
    for actual_id, target in accounts.items():
        entry = data["accounts"][actual_id].get("loan")
        if entry is None:
            continue
        where = f"accounts: {export.accounts[actual_id].name}"
        loan = Loan.objects.filter(account=target).first() if isinstance(target, Account) else None
        if loan is None:
            problems.append(f'{where} has "loan", but no loan terms in Reconciled.')
            continue
        try:
            result[actual_id] = LoanHistory(
                loan,
                date.fromisoformat(entry["from"]),
                [
                    (date.fromisoformat(c["date"]), _cents(c["balance_cents"]), _cents(c.get("payment_cents"), True))
                    for c in entry.get("corrections", [])
                ],
                {int(number): date.fromisoformat(day) for number, day in entry.get("link", {}).items()},
            )
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            problems.append(f'{where}: "loan" can\'t be read ({e!r}).')
    return result


def _cents(value, optional=False):
    if type(value) is int and value > 0 or optional and value is None:
        return value
    raise ValueError(f"{value!r} is not a positive number of cents")


def _read_section(data, section, wanted, existing, read_new, problems):
    entries = data.get(section)
    if not isinstance(entries, dict):
        problems.append(f"There's no {section} section.")
        return {}
    result = {}
    for actual in wanted:
        where = f"{section}: {actual.name}"
        entry = entries.get(actual.id)
        if not isinstance(entry, dict):
            problems.append(f"{where} has no entry.")
            continue
        actions = [a for a in ACTIONS if a in entry]
        if len(actions) != 1 or ("skip" in entry and entry["skip"] is not True):
            problems.append(f'{where} needs exactly one of "use", "create" and "skip": true.')
        elif "skip" in entry:
            result[actual.id] = None
        elif "use" in entry:
            use = entry["use"]
            if type(use) is not int or use not in existing:
                problems.append(f"{where} uses {use!r}, which can't be used in this household.")
            else:
                result[actual.id] = existing[use]
        else:
            try:
                result[actual.id] = read_new(entry["create"])
            except ValueError as e:
                problems.append(f"{where}: {e}")
    return result


def _text(new, key):
    value = new.get(key) if isinstance(new, dict) else None
    if not isinstance(value, str) or not value.strip() or len(value) > 255:
        raise ValueError(f'"create" needs a {key}.')
    return value.strip()


def _new_account(new):
    name, account_type = _text(new, "name"), new.get("type")
    if account_type not in Account.AccountType.values:
        raise ValueError(f'"create" needs a type: {", ".join(Account.AccountType.values)}.')
    return NewAccount(name, account_type)


def _new_category(new):
    name = _text(new, "name")
    parent = _text(new, "parent") if new.get("parent") is not None else None
    income = new.get("income", False)
    if not isinstance(income, bool):
        raise ValueError('"income" is true or false.')
    found = {(c.parent.name.casefold() if c.parent_id else None, c.name.casefold()): c for c in
             Category.objects.select_related("parent")}
    taken = found.get((parent and parent.casefold(), name.casefold()))
    if taken is not None:
        raise ValueError(f'{_label(taken)} exists already. Use its id, {taken.pk}.')
    above = found.get((None, parent.casefold())) if parent else None
    if above is not None and above.is_tab_group:
        raise ValueError(f"{above.name} is a tab group.")
    if above is not None and is_income(above) != income:
        raise ValueError(f"{above.name} {'is' if is_income(above) else 'is not'} an Income category in Reconciled.")
    return NewCategory(name, parent, income)
