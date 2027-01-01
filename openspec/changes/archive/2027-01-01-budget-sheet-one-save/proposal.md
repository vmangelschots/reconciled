# Proposal

Issue: #93

## Why

Each part of a pot's budget sheet saves in its own way. The rule has Save and
Cancel in the middle of the sheet, Edit bills has its own pair, and Buffer and
Counts as saving save the moment they are ticked - except that Buffer on a pot
without a maximum waits for the rule's Save. It is hard to tell what is saved,
and Cancel doesn't undo a toggle. On a phone the pot's name and the close
button also scroll away, so you lose track of which pot you are editing.

## What Changes

- The budget sheet has one Save and one Cancel, in a bar at its bottom that
  appears when something changed and stays visible while the sheet scrolls. It
  covers the rule with its condition, Edit bills, Buffer and Counts as saving.
- Buffer and Counts as saving no longer save when ticked; they wait for Save.
- Save stores everything or nothing: when one part is refused, no part is saved
  and the sheet stays open with the changes.
- Cancel puts everything back as it was and keeps the sheet open. Today the
  rule's Cancel closes the sheet.
- Closing the sheet, or following a link in it, with unsaved changes asks
  before discarding them.
- Warnings that appear today when ticking off Buffer or switching a rule appear
  on Save, together in one dialog.
- The pot's name, its caption and the close button stay at the top of the sheet
  while it scrolls, on phones and wider screens.
- Separate actions stay immediate: Autofill, Remove rule, Use default, one pot
  or split, To review's Update and Add as bill, and a transaction's category.
  Those that would replace or conflict with unsaved changes wait until the
  changes are saved or cancelled.

Out of scope: the year plan's sheet and the report's transactions sheet, and a
warning when leaving with the browser's Back button or reloading.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `budget-overview`: the budget sheet gets one Save, asks before discarding
  changes and keeps its header in view; Buffer, Counts as saving, a rule's
  condition and unmarking a buffer are saved with it.
- `bill-budgets`: Edit bills is saved and cancelled with the sheet's Save and
  Cancel.

## Impact

- Frontend: `BudgetSheet.jsx`, `BudgetEditor.jsx`, `envelopes/PotSettings.jsx`,
  `api/categories.js` and the Budgets page tests.
- Backend: one new endpoint on a category that saves the sheet's changes in one
  database transaction, reusing the checks of the existing rule, limit, bills
  and category endpoints. Those endpoints stay as they are for their other
  users. No model changes or migrations.
