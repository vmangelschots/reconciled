# Design

## Context

See proposal.md for the motivation. What shapes the approach:

- An account's balance is its starting balance plus all its rows
  (`Account.current_balance_cents`). The starting balance has no date, so for an
  existing account it already contains everything before its first row.
- Every non-income category is a pot, and there is no archived category.
- Pots count rows from the budget's start month on. Rows in a tab count as budget
  money whatever their date.
- `HouseholdScoped` managers need a bound household (`household_context`).
- Actual's export is a zip with a SQLite file, `db.sqlite`. Its layout was checked
  against the user's export of 2 January 2027: every transfer has a matching
  other side, every split adds up, and all on-budget rows have a category.
- That export's off-budget accounts (house, car, loans) change value through
  ordinary rows without a category, like "verhoging waarde". Reports would count
  those as income or spending.

## Goals / Non-Goals

**Goals:**
- Nothing from the boundary on changes: balances, pots, To assign.
- Anything that can't be carried over exactly is reported, never dropped silently.

**Non-Goals:**
- Merging with or deduplicating against existing rows.
- Supporting every Actual version, or being run regularly.

## Decisions

### 1. A management command using the app's models
It gets one database transaction, household scoping and the constraints. The REST
API saves per request and needs a browser session; MCP can't create accounts or
categories. Raw SQL would repeat rules the app already has.

Usage, in order:

    manage.py import_actual export.zip --household 1 --before 2026-10-01 --write-mapping map.json
    manage.py import_actual export.zip --household 1 --before 2026-10-01 --mapping map.json
    manage.py import_actual export.zip --household 1 --before 2026-10-01 --mapping map.json --commit

Without `--commit` it does all the work and rolls back, so the dry run tests the
real thing.

### 2. The boundary is explicit and checked
`--before` is required: only rows dated before it are read. The command refuses
when the household has any transaction dated before it, which also stops a second
run from importing twice, and when it is later than the budget's start month,
because rows inside the budget would change pots and To assign.

**Named exceptions.** A payment made just before the boundary can already be in
Reconciled, because the bank booked it after. `--allow-before ID`, once per
transaction, lets the household keep that row. The refusal lists the rows in the
way with their ids. An allowed row stays as it is and is left out when an
account's balance is compared with Actual's, so the same payment must not be in the
export. If it is, it shows up as a gap. Only rows in Everyday and Savings accounts
can be allowed, and an id that isn't in the way is refused.

### 3. Starting balances absorb the history
For a mapped existing account: new starting balance = old starting balance minus
the sum of the imported rows. Balances from the boundary on are then unchanged by
construction.

In Everyday and Savings accounts, Actual's own "Starting Balance" rows become part
of the starting balance instead of transactions, as they are not income. They are
recognised by their flag, payee or category: older rows don't have the flag.
Valued accounts keep theirs as a dated value (decision 4b). What remains in the starting balance
after that, beyond Actual's opening amount, is the **gap**: the difference between
Actual's balance at the boundary and what Reconciled started with. A gap means
missing or extra transactions somewhere. The report lists it per account and a
commit is refused unless `--allow-gaps` is given.

A new account gets Actual's opening amount as its starting balance. It must end at
zero at the boundary, otherwise today's net worth would change. If it doesn't, the
command refuses and asks to map it to an account or skip it. New accounts that are
closed in Actual are archived.

*Alternative:* leave starting balances alone. Every balance would then count the
old money twice.

### 4. A mapping file, with suggestions
JSON, keyed by Actual id with the name beside it for reading. Each entry says
`"use": <Reconciled id>`, `"create": {...}` or `"skip": true`. `--write-mapping`
suggests an existing account or category with the same name (case ignored) and
otherwise proposes creating it. A new account needs a type, which Actual doesn't
record: on-budget accounts are suggested as checking, and off-budget ones get no
type, so the user has to choose between property, loan and investment.

Skipping an account leaves out its rows. Skipping a category imports its rows
uncategorized. An Actual group becomes a top-level category and its categories
subcategories; an income group becomes an Income category. Two Actual accounts
can't use the same Reconciled account. Only categories used by
imported rows are listed. Tabs and tab groups can't be a target, since rows in a
tab would change today's budget money. An entry that is missing, or points at
something outside the household, stops the run.

### 4b. Value changes become value adjustments
In an investment, property or loan account, rows that are no transfer and have no
category, its "Starting Balance" included, become value adjustments: one per day,
holding Actual's balance at the end of that day. Reports leave those out, and
keeping the opening dated means a house counts in net worth from the day it was
added, not from the start of the history. Transfers, like loan payments, stay
transactions; one whose other side isn't imported counts as a value change.

A dated value overrides the starting balance, so in an existing valued account the
starting balance can't absorb a difference with Actual. It becomes 0, and when
Actual's last value differs from what Reconciled started with, one more adjustment
on the day before the boundary sets Reconciled's value. That is an out-of-date
value in Actual rather than a missing transaction, so it is reported but doesn't
need `--allow-gaps`. Splits in these accounts are imported as separate rows.

*Alternative:* import them as they are. The house alone would show its
whole value as income in the month it was added.

### 4c. A loan with a schedule gets its installments back
Actual held loan balances that were set by hand now and then, so importing them
shows months of repayment on one day. When the loan has its terms in Reconciled,
its schedule knows better. The mapping entry of such an account can say:

    "use": 7,
    "loan": {
      "from": "2020-02-01",
      "corrections": [{"date": "2021-06-10", "balance_cents": 9000000, "payment_cents": 50000}],
      "link": {"17": "2021-06-30"}
    }

- None of Actual's rows in the account are imported. The loan's setup day moves back
  to `from`, the corrections are added, and the loan is posted again from its
  schedule (`loans._repost`), which matches the imported payments as it does for
  new ones. Each month then has its own principal and interest.
- A payment that was a transfer to the loan becomes an ordinary payment with its
  category, because the schedule already posts the principal. Reports count it as
  money out with its principal as saving, as they do from the boundary on.
- `link` ties an installment to the payment Actual has on that day, for one with
  another amount, as "Link payment" does.
- The schedule must come within 1.00 of what Reconciled started with at the
  boundary, or the run is refused. The balance today must stay exactly the same, as
  for every account. Payments to the loan that settle no installment are reported.

*Alternative:* spread the jumps evenly over the months. The principal would be a
guess and no payment would be linked.

### 5. Reading Actual
Only `db.sqlite` is extracted, to a temporary folder, and opened read-only.
Deleted rows are left out and merged payees and categories resolved through
`payee_mapping` and `category_mapping`. Amounts are already integer cents. An
unknown layout stops the run with what is missing.

### 6. Transfers and splits
- **Transfers** use the exact pair Actual recorded, through
  `transfers.link_pair`, never the closest-date search in `link_transfer`.
  `link_pair` clears categories, so for a transfer between a budget account and
  another one the budget side's category is put back afterwards, as the
  account-transfers spec allows.
- **Half a transfer**, with its other side skipped or on or after the boundary, is
  imported as an ordinary transaction and reported.
- **Splits** go through `splits.save_split` with categories; transfer parts are
  then linked by their exact pair. Zero parts are dropped, and an amount the parts
  don't cover becomes an uncategorized part.
- **Splits Reconciled doesn't allow**, with parts of mixed signs or only one part
  left, become one ordinary transaction per part. The total stays the same. They
  are reported.
- **Zero-amount rows** are skipped and reported, as the app refuses them.
- A row without a payee gets "Transfer to/from X" or "No payee".

Categories come in confirmed, as chosen by the user.

### 7. Checks before committing
Inside the transaction, after writing, each must hold or everything rolls back:
- each account's balance at the day before the boundary equals Actual's, plus the
  accepted gap (loans of decision 4c: within 1.00 of Reconciled's);
- every existing account's current balance, every pot's balance and To assign are
  the same as before the run;
- new accounts are at zero, and loans are matched again first (`sync_loans`), as
  the Budgets page would do later: an imported payment must not settle an
  installment;
- imported rows, plus skipped and converted ones, add up to the rows read.

The run holds the household's sync lock (`household_lock`), so a bank sync can't
write in between.

### 8. No spec, and the code goes away
A main spec for something deleted a week later would be noise, so the rules live
here and in the archived change. Keeping it in its own package makes removal one
folder and one settings line.

## Risks / Trade-offs

- [The export's layout differs from what is assumed] → Checked against the real
  file first (1.1), and the command stops on an unknown layout.
- [Something is wrong after all] → A Download backup from Settings is made first;
  restoring it undoes the import, after which banks must be reconnected.
- [Accounts started in Reconciled on different days] → Rows between the boundary
  and a later account's first row aren't imported; they show up as that account's
  gap.
- [Many old categories clutter the Budgets page] → Map them to existing ones; the
  report says how many pots would be created.
- [The export holds private financial data] → It is never committed; tests use a
  small made-up SQLite file built in the test.

## Migration Plan

1. Restore a production backup locally, and run the dry run and commit there.
2. Look through the local result in the app.
3. Merge and deploy, download a fresh production backup, and copy the export and
   mapping into the backend pod.
4. Dry run, then commit, in the pod. Remove the two files from the pod.
5. Remove the command in a follow-up pull request.
