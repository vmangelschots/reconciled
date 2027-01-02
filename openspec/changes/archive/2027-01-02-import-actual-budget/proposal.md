# Proposal

## Why

The years before Reconciled live in Actual Budget. Bringing them over puts the
whole history in one place, so reports and net worth go back further and Actual
can be retired. It happens once, so it doesn't deserve a feature in the app.

## What Changes

- A management command, `import_actual`, reads an Actual export (zip) and adds
  its accounts, categories and transactions, with splits and transfers, to one
  existing household.
- Only transactions dated before a given day, the boundary, are imported. The
  household must have nothing dated before it, except rows named one by one.
- Starting balances of existing accounts are lowered by what is imported into
  them, so every balance from the boundary on stays exactly as it is now.
- A mapping file says which Actual account and category becomes which one in
  Reconciled. The command writes a first version to edit.
- It is a dry run unless told to commit, and a commit is all or nothing.
- The command is removed in a follow-up once the import is done and checked.

Out of scope: Actual's monthly budgets, goals, schedules, rules and reports;
anything dated on or after the boundary; a page or API endpoint for this.

## Capabilities

### New Capabilities

None. This is temporary operator tooling: the app behaves as its specs already
say, so the change sets `skip_specs: true`. The rules the command follows are in
design.md.

### Modified Capabilities

None.

## Impact

- Backend: a new `actualimport` package with the command and its tests, listed
  in `INSTALLED_APPS`. No models, migrations, endpoints or new dependencies.
- Data: new categories each become a pot without a rule on the Budgets page,
  unless they are mapped to an existing category.
- Reports, balance history and history-based category guesses will see the older
  transactions. Today's balances, pots and To assign don't change.
