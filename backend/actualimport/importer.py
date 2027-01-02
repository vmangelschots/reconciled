"""Writes an Actual export into the current household. See design.md of the
import-actual-budget change for every rule here.

run() does all the work and the checks; the command wraps it in a transaction
and rolls back unless told to commit.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta

from django.db import IntegrityError
from django.db.models import Sum

from accounts.models import VALUED_TYPES, Account, LoanCorrection
from budgets.envelopes import has_pot, outflow_by_pot, pot_of, to_assign
from budgets.models import BudgetSettings, Category, PotFill
from budgets.summary import budgeted_categories
from budgets.utils import today
from transactions import loans, splits, transfers
from transactions.adjustments import ADJUSTMENT_PAYEE, recompute_adjustments
from transactions.models import Transaction

from .mapping import NewAccount, NewCategory
from .reader import Row

NO_PAYEE = "No payee"
# How far a loan's schedule may be from Reconciled at the boundary.
SCHEDULE_MARGIN_CENTS = 100
LOOSE_PAYMENTS = "Payments to a loan that settle no installment"
HALF_TRANSFERS = "Transfers whose other side isn't imported"
UNEVEN_SPLITS = "Splits whose parts don't add up; the rest is uncategorized"


class ImportRefused(Exception):
    def __init__(self, problems):
        super().__init__("\n".join(problems))
        self.problems = problems


def euro(cents):
    return f"{cents / 100:,.2f}"


@dataclass
class AccountResult:
    name: str
    target: str
    actual_cents: int
    # None for a new account.
    old_start_cents: int | None
    new_start_cents: int = 0
    # What the account must have on the day before the boundary.
    target_cents: int = 0
    gap_cents: int = 0
    # The gap was settled by a value adjustment.
    valued: bool = False
    # How many payments were matched to the loan's schedule, which replaces
    # Actual's balances; None for any other account.
    installments: int | None = None


@dataclass
class Report:
    accounts: list[AccountResult] = field(default_factory=list)
    skipped_accounts: list[str] = field(default_factory=list)
    # What became of each of Actual's rows, counted.
    outcomes: Counter = field(default_factory=Counter)
    # {heading: lines} for what couldn't be carried over exactly.
    notes: dict[str, list[str]] = field(default_factory=dict)
    new_categories: int = 0
    new_pots: int = 0
    allowed: int = 0

    def note(self, heading, line):
        self.notes.setdefault(heading, []).append(line)

    @property
    def gaps(self):
        return [a for a in self.accounts if a.gap_cents and not a.valued]


@dataclass
class _Written:
    """A row on its way in: the transaction and what still has to happen."""

    row: Row
    transaction: Transaction
    # The parts of a split, in order, when it stays one.
    lines: list[Row] = field(default_factory=list)


def check_boundary(before, allowed_ids):
    """Refuses when the household has rows before the boundary that aren't
    allowed by name, or when rows could land inside the budget."""
    start = BudgetSettings.load().start_month
    if start is not None and before > start:
        raise ImportRefused([f"Budgeting starts on {start}. Rows from then on would change pots: use {start}."])
    rows = {t.pk: t for t in Transaction.objects.ledger_rows().filter(date__lt=before).select_related("account")}
    unknown = allowed_ids - set(rows)
    if unknown:
        ids = ", ".join(map(str, sorted(unknown)))
        raise ImportRefused([f"Not a transaction before {before}, so it needs no exception: {ids}."])
    for pk in allowed_ids:
        if not rows[pk].account.is_budget_account:
            raise ImportRefused([f"{pk} isn't in an Everyday or Savings account, so it can't be allowed."])
    blocking = [t for pk, t in sorted(rows.items()) if pk not in allowed_ids]
    if blocking:
        raise ImportRefused(
            [
                f"The household has {len(blocking)} transactions before {before}:",
                *(f"  {t.pk}: {t.date} {t.account} {t.payee} {euro(t.amount_cents)}" for t in blocking[:20]),
                *(["  ..."] if len(blocking) > 20 else []),
                "An import ran already, or name each one to keep with --allow-before.",
            ]
        )


class Importer:
    def __init__(self, export, mapping, before, allowed_ids=()):
        self.export = export
        self.mapping = mapping
        self.before = before
        self.eve = before - timedelta(days=1)
        self.allowed_ids = set(allowed_ids)
        self.report = Report()
        self.accounts = {}
        self.categories = {}
        self.leaves = {leaf.id: leaf for row in export.rows for leaf in (row.parts if row.is_split else [row])}
        # {Actual row id: Transaction}, to link transfers by their exact pair.
        self.written = {}

    def run(self):
        check_boundary(self.before, self.allowed_ids)
        self.report.allowed = len(self.allowed_ids)
        before = self._snapshot()
        old_starts = {a.pk: a.starting_balance_cents for a in Account.objects.all()}
        self._create_accounts()
        self._create_categories()
        for actual in self.export.accounts.values():
            if self.accounts.get(actual.id) is None:
                self._skip_account(actual)
        written = []
        for actual_id, account in self.accounts.items():
            written += self._write_account(actual_id, account, old_starts.get(account.pk))
        self._write(written)
        self._link_transfers()
        self._post_loans()
        self._archive_closed()
        self._check(before)
        return self.report

    # --- Before writing ---------------------------------------------------------

    def _snapshot(self):
        """What the import must leave as it is."""
        # As the Budgets page does: matching loan payments posts installments.
        loans.sync_loans(today())
        figures = {f"the balance of {a.name} ({a.pk})": a.current_balance_cents for a in Account.objects.all()}
        start = BudgetSettings.load().start_month
        if start is not None:
            categories = list(budgeted_categories())
            mapping = pot_of(categories)
            filled = dict(
                PotFill.objects.filter(month__gte=start).values_list("category").annotate(total=Sum("amount_cents"))
            )
            spent = outflow_by_pot(mapping, start)
            for c in categories:
                if mapping[c.pk] == c.pk:
                    figures[f"the pot {c.name} ({c.pk})"] = filled.get(c.pk, 0) - spent.get(c.pk, 0)
            figures["To assign"] = to_assign(start, mapping)
        return figures

    def _create_accounts(self):
        problems = []
        for actual_id, target in self.mapping.accounts.items():
            if isinstance(target, NewAccount):
                balance = self.export.balance(actual_id)
                if balance:
                    problems.append(
                        f"{target.name} has {euro(balance)} on {self.eve}. A new account must end at 0, or today's"
                        " net worth would change: use an existing account or skip it."
                    )
                target = Account.objects.create(
                    name=target.name, account_type=target.account_type, starting_balance_cents=0
                )
            if target is not None:
                self.accounts[actual_id] = target
        if problems:
            raise ImportRefused(problems)

    def _create_categories(self):
        created = {}
        for actual_id, target in self.mapping.categories.items():
            if isinstance(target, NewCategory):
                parent = self._category(created, target.parent, None, target.income) if target.parent else None
                target = self._category(created, target.name, parent, target.income)
            self.categories[actual_id] = target
        self.report.new_categories = len(created)
        fresh = Category.objects.select_related("parent").filter(pk__in=[c.pk for c in created.values()])
        self.report.new_pots = sum(has_pot(c) for c in fresh)

    def _category(self, created, name, parent, income):
        """The category of this name, made on first use. Only a parent can
        exist already: read_mapping refuses the rest."""
        key = (parent and parent.pk, name.casefold())
        if key not in created:
            existing = Category.objects.filter(name__iexact=name, parent__isnull=True).first() if not parent else None
            if existing is not None:
                return existing
            kind = Category.BudgetKind.INCOME if income else Category.BudgetKind.MANUAL
            created[key] = Category.objects.create(name=name, parent=parent, budget_kind=kind)
        return created[key]

    # --- Deciding what each row becomes -----------------------------------------

    def _skip_account(self, actual):
        rows = [r for r in self.export.rows if r.account == actual.id]
        self.report.skipped_accounts.append(f"{actual.name}: {len(rows)} rows, balance {euro(self.export.balance(actual.id))}")
        for row in rows:
            self._count("in a skipped account", row)

    def _count(self, outcome, row):
        self.report.outcomes[outcome] += 1 + len(row.parts)

    def _describe(self, row):
        name = self.export.accounts[row.account].name
        return f"{row.date} {name} {row.payee or self._payee(row)} {euro(row.cents)}"

    def _payee(self, row):
        if row.payee:
            return row.payee[:255]
        if row.transfer_account in self.export.accounts:
            target = self.accounts.get(row.transfer_account)
            name = target.name if target else self.export.accounts[row.transfer_account].name
            return f"Transfer {'to' if row.cents < 0 else 'from'} {name}"[:255]
        return NO_PAYEE

    def _other_side(self, row):
        """The row's exact other side, when it is imported too."""
        other = self.leaves.get(row.transfer) if row.transfer else None
        if other is None or other.transfer != row.id or other.cents != -row.cents or not row.cents:
            return None
        # A loan's schedule posts the principal; its payment is no transfer.
        if {row.account, other.account} & self.mapping.loans.keys():
            return None
        return other if self.accounts.get(other.account) else None

    def _write_account(self, actual_id, account, old_start):
        """Plans one account's rows, and sets its starting balance and value
        adjustments. Returns the rows to write."""
        rows = [r for r in self.export.rows if r.account == actual_id]
        actual_cents = sum(r.cents for r in rows)
        valued = account.account_type in VALUED_TYPES
        result = AccountResult(
            self.export.accounts[actual_id].name, account.name, actual_cents, old_start, valued=valued
        )
        self.report.accounts.append(result)
        if actual_id in self.mapping.loans:
            for row in rows:
                self._count("replaced by the loan's schedule", row)
            result.target_cents, result.installments = old_start, 0
            account.starting_balance_cents = 0
            account.save(update_fields=["starting_balance_cents", "updated_at"])
            return []
        opening = imported = balance = 0
        values, written = {}, []
        for row in rows:
            balance += row.cents
            for item in self._plan(row, valued):
                if item.opening and not valued:
                    opening += item.cents
                    self._count("starting balance", item)
                elif valued and not item.category and self._other_side(item) is None:
                    values[item.date] = None
                    self._count("value change", item)
                    if item.transfer:
                        self.report.note(HALF_TRANSFERS, self._describe(item))
                else:
                    imported += item.cents
                    self._count("imported", item)
                    written.append(self._transaction(item, account))
            if row.date in values:
                values[row.date] = balance
        target = result.target_cents = actual_cents if old_start is None else old_start
        result.gap_cents = target - actual_cents
        if not rows:
            # Nothing to absorb: the account stays as it is.
            result.new_start_cents, result.gap_cents = account.starting_balance_cents, 0
            return []
        if valued:
            result.new_start_cents = 0
            if result.gap_cents:
                values[self.eve] = target
        else:
            result.new_start_cents = target - imported
        account.starting_balance_cents = result.new_start_cents
        account.save(update_fields=["starting_balance_cents", "updated_at"])
        Transaction.objects.bulk_create(
            Transaction(
                account=account, date=day, amount_cents=0, payee=ADJUSTMENT_PAYEE, is_adjustment=True,
                adjustment_value_cents=value,
            )
            for day, value in sorted(values.items())
        )  # fmt: skip
        return written

    def _plan(self, row, valued):
        """The rows `row` becomes: itself, or a split Reconciled doesn't allow
        as one row per part. Zero amounts are left out and counted."""
        if not row.is_split:
            return self._without_zeros([row])
        rest = row.cents - sum(p.cents for p in row.parts)
        parts = self._without_zeros(row.parts)
        if rest:
            self.report.note(UNEVEN_SPLITS, self._describe(row))
            parts.append(Row(f"{row.id}:rest", row.account, row.date, rest, row.payee))
        if len(parts) > 1 and not valued and len({p.cents > 0 for p in parts}) == 1:
            return [Row(**{**vars(row), "parts": parts})]
        # The split itself has no row of its own any more.
        self.report.outcomes["split into separate rows"] += 1
        self.report.note("Splits imported as separate rows", self._describe(row))
        return [Row(**{**vars(p), "payee": p.payee or row.payee, "notes": p.notes or row.notes}) for p in parts]

    def _without_zeros(self, rows):
        for row in rows:
            if not row.cents:
                self._count("zero amount, left out", row)
                self.report.note("Zero amounts, left out", self._describe(row))
        return [r for r in rows if r.cents]

    def _transaction(self, row, account):
        return _Written(
            row,
            Transaction(
                account=account,
                date=row.date,
                amount_cents=row.cents,
                payee=self._payee(row),
                notes=row.notes,
                category=self._category_of(row),
            ),
            row.parts,
        )

    def _category_of(self, row):
        return self.categories.get(row.category) if row.category else None

    # --- Writing ------------------------------------------------------------------

    def _write(self, written):
        written.sort(key=lambda w: w.row.date)
        Transaction.objects.bulk_create([w.transaction for w in written])
        for w in written:
            if not w.lines:
                self.written[w.row.id] = w.transaction
                continue
            splits.save_split(
                w.transaction,
                [splits.SplitLine(p.cents, self._category_of(p), notes=self._part_notes(w.row, p)) for p in w.lines],
            )
            for line, part in zip(w.lines, w.transaction.parts.order_by("pk"), strict=True):
                self.written[line.id] = part
        for account in self.accounts.values():
            recompute_adjustments(account.pk)

    def _part_notes(self, row, part):
        """A part takes its split's payee, so another one goes in its notes."""
        if part.payee and part.payee != row.payee:
            return f"{part.payee}: {part.notes}" if part.notes else part.payee
        return part.notes

    def _link_transfers(self):
        done = set()
        for actual_id, transaction in self.written.items():
            row = self.leaves.get(actual_id)
            if row is None or not row.transfer or actual_id in done:
                continue
            if row.transfer_account in self.mapping.loans:
                continue
            other = self._other_side(row)
            if other is None:
                self.report.note(HALF_TRANSFERS, self._describe(row))
                continue
            done |= {row.id, other.id}
            sides = [(row, transaction), (other, self.written[other.id])]
            transfers.link_pair(transaction, self.written[other.id])
            for side, t in sides:
                category = self._category_of(side)
                if category is None:
                    continue
                if transfers.category_keeps_link(t):
                    Transaction.objects.filter(pk=t.pk).update(category=category)
                else:
                    self.report.note("Transfers that lost their category", self._describe(side))

    def _post_loans(self):
        """Posts each loan of the mapping again, from its first day in Actual."""
        results = dict(zip(self.accounts, self.report.accounts, strict=True))
        for actual_id, history in self.mapping.loans.items():
            loan = history.loan
            payments = [
                (row, self.written[row.id])
                for row in self.leaves.values()
                if row.transfer_account == actual_id and row.id in self.written
            ]
            try:
                for day, balance_cents, payment_cents in history.corrections:
                    LoanCorrection.objects.create(
                        loan=loan, date=day, balance_cents=balance_cents, payment_cents=payment_cents
                    )
                loan.setup_date = history.start
                loan.save(update_fields=["setup_date", "updated_at"])
                loans._repost(loan, today())
                for number, day in history.links.items():
                    found = [t for row, t in payments if row.date == day]
                    if len(found) != 1:
                        raise ImportRefused([f"{loan.account.name}: {len(found)} payments on {day} to link."])
                    loans.link_payment(loan, number, found[0])
            except (loans.LoanError, IntegrityError) as e:
                raise ImportRefused([f"{loan.account.name}: {e}"]) from e
            posted = set(loan.adjustments.filter(loan_payment__isnull=False).values_list("loan_payment", flat=True))
            results[actual_id].installments = loan.adjustments.filter(
                loan_payment__isnull=False, loan_payment__date__lt=self.before
            ).count()
            for row, payment in payments:
                if payment.pk not in posted:
                    self.report.note(LOOSE_PAYMENTS, self._describe(row))

    def _archive_closed(self):
        for actual_id, account in self.accounts.items():
            if isinstance(self.mapping.accounts[actual_id], NewAccount) and self.export.accounts[actual_id].closed:
                account.archived = True
                account.save(update_fields=["archived", "updated_at"])

    # --- After writing --------------------------------------------------------------

    def _check(self, before):
        problems = []
        for result, account in zip(self.report.accounts, self.accounts.values(), strict=True):
            account = Account.objects.get(pk=account.pk)
            rows = account.transactions.ledger_rows().filter(date__lt=self.before).exclude(pk__in=self.allowed_ids)
            balance = account.starting_balance_cents + (rows.aggregate(total=Sum("amount_cents"))["total"] or 0)
            margin = 0 if result.installments is None else SCHEDULE_MARGIN_CENTS
            if abs(balance - result.target_cents) > margin:
                problems.append(f"{account.name} has {euro(balance)} on {self.eve}, not {euro(result.target_cents)}.")
        after = self._snapshot()
        for name, cents in after.items():
            # New accounts and pots must be empty.
            if cents != before.get(name, 0):
                problems.append(f"{name} would change from {euro(before.get(name, 0))} to {euro(cents)}.")
        problems += [f"{name} would disappear." for name in before.keys() - after.keys()]
        read = sum(1 + len(r.parts) for r in self.export.rows)
        # The rest of a split that didn't add up is a part Actual doesn't have.
        added = len(self.report.notes.get(UNEVEN_SPLITS, []))
        if sum(self.report.outcomes.values()) != read + added:
            problems.append(f"{read} rows were read, but {sum(self.report.outcomes.values()) - added} accounted for.")
        if problems:
            raise ImportRefused(problems)
