# Tasks

## 1. Save the sheet in one request (backend)

- [x] 1.1 Move the bodies of `set_budget`, `set_limit` and `set_bills` into functions that raise an error carrying the response data, with the actions calling them; verify the existing `budgets` tests pass unchanged
- [ ] 1.2 Add `PUT /api/categories/<id>/sheet/` that applies unmarking, rule, limit, bills, marking and counts as saving in one transaction; verify with tests for each part alone, a rule with both toggles, a month's own amount with a rule switch, and switching to Bills with its bills
- [ ] 1.3 Cover refusals and order: a refused part leaves every other part unsaved, unmark plus a rule without a maximum works and clears dependents' conditions, mark plus Save up to works, and loan categories, tabs and another household's category are refused; verify with tests

## 2. One draft for the sheet (frontend)

- [ ] 2.1 Add `saveCategorySheet` to `api/categories.js` and a `useBudgetDraft` hook with `changed`, `problem` and `payload`; verify with unit tests for every rule kind, "only for <Month>", conditions, bills, 400 against 400.00, and Buffer on and off again restoring the rule
- [ ] 2.2 Make `BudgetEditor` the rule's fields and `PotSettings` two controlled checkboxes on that draft, removing their own saving, `markBuffer` and `bufferPending`; verify with component tests that ticking a toggle sends no request
- [ ] 2.3 Lay out the sheet as header, scrolling body and bar, with the bar shown when something changed or bills are being edited, and Save and Cancel working as specified; verify with `BudgetSheet` tests for the "One Save", "saves everything or nothing" and bills scenarios

## 3. Questions and separate actions (frontend)

- [ ] 3.1 Ask the rule switch, Income and dependent pots questions in one dialog on Save, and stop when the dependents can't be looked up; verify with tests for one question, two questions, Cancel keeping the changes, and the failed lookup
- [ ] 3.2 Ask before discarding on close, Escape, a tap outside and the sheet's links; verify with tests for Keep editing, Discard, a followed link, and no question without changes
- [ ] 3.3 Make Remove rule, Use default, one pot and split unavailable with unsaved changes, hide To review while bills are edited, and keep the draft through Autofill and a changed transaction category; verify with tests
- [ ] 3.4 Update the existing Budgets page tests to the one Save; verify `npm test`, `npm run lint` and `npm run build` pass

## 4. Integration check

- [ ] 4.1 Run `python manage.py test` in `backend/` against Postgres; verify all pass
- [ ] 4.2 With the `run-reconciled` skill, at phone and desktop width, edit a Top up to pot, a Bills pot and a buffer; verify by screenshot that the name, close button and bar stay in view while scrolling, also at a phone height reduced by an on-screen keyboard, and that the saved values show after a reload

## Workflow follow-up

- Work on branch `change/budget-sheet-one-save`, committing per task group (`Apply budget-sheet-one-save tasks X.Y-X.Z: ...`).
- Archive the change on its branch before the PR is merged. The PR says `Fixes #93`.
