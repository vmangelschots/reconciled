# Tasks

## 1. Reading the export

- [x] 1.1 Confirm the reading of the user's real export, kept outside the repository (its layout, splits and transfers are checked already); verify by comparing each account's balance with Actual's own account list (done by the agent, in the user's browser)
- [x] 1.2 Add the `actualimport` package with a reader that returns accounts, categories and transactions before a date; verify with tests on a made-up SQLite export covering deleted rows, merged payees and categories, starting balances, and an unknown layout

## 2. The mapping

- [x] 2.1 Write the mapping file with suggestions (`--write-mapping`); verify with tests for a name match, a new account and category, an income group, and a category no imported row uses
- [x] 2.2 Read and check a mapping; verify with tests that a missing entry, a tab or tab group, and an id from another household each stop the run

## 3. The import

- [x] 3.1 Create accounts, categories and plain transactions and adjust starting balances; verify with tests for an existing account, a gap with and without `--allow-gaps`, an account with value adjustments, a closed account, and a new account that doesn't end at zero
- [x] 3.2 Turn value changes in valued accounts into value adjustments (design decision 4b); verify with tests for an opening value, two changes on one day, a value that differs from Reconciled's at the boundary, a loan with transfers in between, and that the spending report counts none of them
- [x] 3.3 Link transfers; verify with tests for two same-amount transfers close together, an external transfer keeping its category, and half a transfer
- [x] 3.4 Import splits; verify with tests for an ordinary split, a transfer part, a zero part, parts that don't add up, and mixed signs
- [x] 3.5 Post a loan with a schedule from its own terms (design decision 4c); verify with tests for payments matched per month, a correction, a payment linked by hand, a schedule that doesn't fit the boundary, and a mapping entry for an account without loan terms

## 4. The command

- [x] 4.1 Add `import_actual` with its dry run, `--commit`, the boundary checks and the sync lock; verify with tests that a dry run changes nothing, a second commit is refused, a boundary after the start month is refused, a row before the boundary is refused unless named with `--allow-before`, and a running sync stops it
- [x] 4.2 Add the checks of design decision 7 and the report; verify with tests that a failed check rolls everything back and that balances, pots and To assign are the same after a commit

## 5. Integration check

- [x] 5.1 Run `python manage.py test` in `backend/` against Postgres; verify all pass
- [x] 5.2 Import the real export into a local restore of a production backup; verify that the balances match Actual at the boundary and that `check_household_integrity` is all clear, and have the user look through the result in the app

## Workflow follow-up

- Work on branch `change/import-actual-budget`, committing per task group.
- Archive the change on its branch before the PR is merged.
- After the deploy, run the import in production following design.md's Migration Plan, only when the user says so.
- Remove the command in a follow-up pull request.
