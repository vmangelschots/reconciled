# Tasks

## 1. Data model and migration

- [x] 1.1 Add `PotFill` (category, month, amount_cents; unique per category and month; household-scoped), `CategoryLimit.cap_cents`, `PlanBudget.cap_cents`, `BudgetSettings.removed_caps` and the new `budget_kind` values with `none` as default (design 1, 3, 4); verify `python manage.py makemigrations --check` is clean and a model test shows one household can't see another's fills
- [x] 1.2 Write the data migration (design, Migration Plan 2): monthly with limits to `top_up`, without to `none`, caps under a budgeted parent removed and recorded in `removed_caps`, draft plan budgets likewise, `start_month` cleared, plus the reverse migration; verify with a migration test covering a top_up, a none, a removed cap and a draft, and a round trip forwards and back
- [x] 1.3 Enforce the rules in the category serializer and views: pot on parent or subcategories not both, Save up to maximum not below the amount, monthly amounts only on Top up to / Add each month / Save up to, nothing by hand on loan categories, kind switches keeping fills and dropping amounts as specified; verify with API tests for "A parent with a pot", "Subcategories with pots", "No monthly limit on a yearly category", "Top up to Add each month", "Monthly to yearly", "Monthly to Bills", "No limit on Mortgage" and a rejected maximum

## 2. Envelope calculation

- [x] 2.1 Write `budgets/rules.py` proposals as pure functions for every kind (design 5), rounding up to the cent; verify with table tests for every scenario in the `fill-rules` spec, including "Overspent last month", "Catching up after a move", "After it was paid", "Nearly there" and "December groceries"
- [x] 2.2 Write the pot mapping and balances in `budgets/envelopes.py`: which pot a category spends from, fills and net outflow from the start month, Filled/Spent/Available per month, carry into the new year, refunds; verify with tests for "Groceries in January", "Left over carries on", "A refund goes back into the pot", "Clothing at New Year", "A subcategory spends from its parent", "Starting in January 2027" and the yearly-budgets scenarios "Spending in any month counts" and "A new year keeps what is left"
- [x] 2.3 Add budget money, waiting and To assign (design 2), now and at a month-end, with internal transfers, splits and value adjustments handled as specified; verify with tests for "Checking and savings", "Moving to savings changes nothing", "Salary comes in", "Filling next month early", "Into an investment account without a category", "An uncategorized salary", "Categorized later" and "No pot anywhere"
- [x] 2.4 Add the shortfall, its two-month-end check, pots below zero, By date pots still short, the verdict and below-proposal flags, and fold in the existing bill rows and missed bills; verify with tests for "Two parts", "Nothing short", "Short at two month-ends", "Bridged in time", "Two pots below zero", "Property tax", "Far off", "Pots to fill", "Everything filled", "A pot below zero" and "A finished month"
- [x] 2.5 Make `month.py` return `envelope_month` and delete the limit totals, pace, `attention_categories`, `attention_yearly`, runway and target-state code; verify the whole `budgets` test suite passes with the removed requirements' tests deleted and no import of the removed functions left (`grep`)

## 3. Envelope API

- [x] 3.1 Add `GET envelopes`, `PUT fills/<category>/<month>` and the batch `PUT fills`, rejecting months before the start, each write returning the fresh headline (design 8); verify with API tests for "Typing a fill", "Lowering a fill", "Before the start" and household isolation
- [x] 3.2 Add Autofill, Fill all (returning before/after) and Undo through the batch endpoint; verify with tests for "Autofill Groceries", "Autofill again changes nothing", "Filling January", "A pot filled more by hand", "Undo" and "A pot for a project"
- [x] 3.3 Add Move with `lower_yearly` only for Yearly sources, writing both fills (and the yearly row) atomically; verify with tests for "From Clothing to Car", "Back to To assign", "Catching up later", "Lowering the budget" and "Not for Top up to"
- [x] 3.4 Add the start month and switch-over endpoints: switch-over with start month and Top up to / Add each month per monthly category, moving the start month later deleting earlier fills, no clearing, and `removed_caps` in the response; verify with tests for "Switching in December", "A cap is removed", "Moving the start later" and "No clearing"
- [x] 3.5 Update removing a pot (fills deleted, balance back to To assign, dialog data with fills and amount back) and month amounts; verify with tests for "Remove a monthly budget", "A parent becomes a group", "Confirm the removal", "A negative pot", "Nothing to list" and "Back to the default"

## 4. Transfers

- [x] 4.1 Allow a category on the budget side of an external transfer without unlinking, reject it on the other side, keep internal transfers as they are, and count it in pots but not in the spending report; verify with tests for "Investing every month", "Not on the investment side", "A bond matures", "Picking a category unlinks" and an unchanged spending report test with a categorized external transfer
- [x] 4.2 Let the category picker offer categories on an external transfer's budget side and show "→ Funds" with its category in the ledger; verify with component tests for "The ledger shows both" and the picker on an external transfer; then run `npm test`

## 5. Budgets page

- [x] 5.1 Add the API client functions for envelopes, fills, autofill, fill all, batch, move, settings and switch-over; verify with cases in the api tests for methods and URLs
- [x] 5.2 Build `SwitchOver` (start month, Top up to / Add each month per monthly budget, removed caps, the note that To assign starts with all Everyday and Savings money) and the page's gate on a missing start month, plus "Months before the start"; verify with page tests for "Switching in December", "A cap is removed" and "Looking back at November"
- [x] 5.3 Build the headline Panel (To assign, shortfall, waiting, Filled and Spent, verdict, Fill all with toast and Undo, hidden before the current month, To assign labelled "Today" in other months) and Needs a look from the envelope response; verify with tests for "Same figures as the Overview", "Another month", "No Fill all in a past month", "Short", "No limits yet", "Pots to fill", "A finished month", "Over and due soon" and "Undo"
- [x] 5.4 Build `EnvelopeTable` with pot rows (rule caption, `FillCell`, Spent, Available in the critical colour below zero, below-proposal mark), groups, covered subcategories, the No pot row, uncategorized and the start month at the end; verify with tests for "A pot with money left", "A pot below zero", "A yearly pot", "A pro-rated pot", "A By date pot", "Save up to", "A December override", "A covered subcategory", "A parent that is only a group", "Two without a budget", "A Bills subcategory" and "Clothing not filled yet"
- [x] 5.5 Add `FillCell` editing (Enter or blur saves, Escape cancels, Tab to the next pot, sums such as 600+12, headline updated from the response) and `PotMenu` with Autofill showing its amount and an Undo toast; verify with tests for "Typing through the list", "Escape", "A sum", "Dividing a year", "Not a sum" and "Autofill Groceries"
- [x] 5.6 Build `MoveDialog` (destination pots and To assign, amount, yearly box only for Yearly sources), its "Cover from…" mode for pots below zero, and Undo toasts (none after lowering a yearly amount); verify with tests for "From Clothing to Car", "Lowering the budget", "Not for Top up to", "Cover Medical", "Undo a move" and "No Undo after lowering"
- [x] 5.7 Update `BudgetSheet` and `BudgetEditor` for the rule kinds (segmented choice, Save up to maximum, By date, Manual), Remove pot with the new dialog, Use default / Remove <Month>'s amount, Bills caption and bill bar in the sheet; verify with the existing sheet tests updated and tests for "Set a limit from the sheet", "Remove a budget from the sheet", "Use the default for a month", "Undo Use default", "Two of three paid", "All paid", "A missed bill" and "A yearly budget shows the viewed month"
- [x] 5.8 Lay out the table for phones (name and Available, then rule, Filled and Spent; decimal keyboard; tapping name opens the sheet) and check it in the running app at 390px with the `run-reconciled` skill; verify with tests for "A phone-width screen" and "Filling on a phone", plus a screenshot at phone and desktop width; then run `npm test`, `npm run lint`, `npm run build`

## 6. Overview, forecast and year plans

- [x] 6.1 Replace the Overview's budget tile with the envelopes tile, and Needs attention's category and yearly warnings with the shortfall, pots below zero and By date pots still short, in the new order; verify with backend and component tests for "A normal month", "Short", "Waiting for a category", "Not started yet", "Everything that needs attention", "A missed bill after the yearly warnings", "Category items open the right month" and "Nothing to do"
- [x] 6.2 Switch the forecast's budget items to pots (design 10), remove the cap and Bills-under-parent exclusions, keep pre-switch behaviour without a start month, and update the "what it counts" text; verify with tests for "Groceries this month", "Over the limit", "Next month", "A cap inside a parent", "Saving for electricity", "Car insurance" and "Partly paid", and that `python manage.py test forecasting` passes
- [x] 6.3 Update year plans for the new kinds (design 11): drafts edit rules with the Save up to maximum and the parent-or-subcategories rule, year totals as planned fills, a Filled actual per pot, and apply writing the maximum; verify with tests for "Save up to in a draft", "Saving for electricity" (year plan), "Left to save", "Caps aren't counted twice", "First visit to 2027", "Filled and spent", and that the existing plan tests pass after the wording changes; then run `npm test`

## 7. MCP, backup and demo

- [x] 7.1 Change the MCP month budget tool to return pots, To assign, the shortfall, waiting and proposals, and the before-the-start answer, updating the tool description; verify with `mcpserver` tests for "Current month", "A parent covers its subcategories", "Yearly budgets" and "Before the start"
- [x] 7.2 Add fills, rule kinds, maximums, `removed_caps` and the start month to the backup format, restoring older backups as Top up to without fills or start month; verify with backup tests for "Fills survive" and "A backup from before envelopes"
- [x] 7.3 Update the demo seed to start envelopes three months back with every rule kind filled and one pot below zero; verify with the seed tests for "Seeding an empty installation" and "Seeding twice changes nothing"

## 8. Integration

- [x] 8.1 Update `openspec/config.yaml`'s project context to describe envelope budgeting instead of monthly limits; verify that `openspec validate envelope-budgeting --strict` still passes
- [x] 8.2 Run the full checks (`python manage.py test`, `npm test`, `npm run lint`, `npm run build`), then walk the switch-over end to end in the running app on a copy of real-shaped demo data: switch over, Fill all, type a fill, move from a yearly pot with and without lowering, see a negative pot and the shortfall, and check the Overview tile and the forecast agree with the Budgets page

## Workflow follow-up

- Create a GitHub issue for this change (enhancement, Reconciled board) and add "Issue: #N" to proposal.md.
- Open a GitHub issue for conditional rules (halving spending money below the buffer threshold) and one for the liquidity report (linking #55).
- Archive the change on its branch before the PR is merged, and open the PR with `Fixes #N`.
