# Proposal

## Why

The household has a rule of its own: when the buffer drops under its goal
(10,000.00 liquid, 20,000.00 with the bond), spending money is halved
until the buffer is filled back up. Today they have to remember this and
change the pot's amount by hand, and remember to change it back.
`liquidity-report` gives reserves a goal and a total, so a fill rule can
now look at a reserve and do this by itself.

Builds on: `liquidity-report` (reserve pots and their goal). Apply it after
that change.

## What Changes

- **A condition on a fill rule.** A Top up to, Add each month or Save up
  to rule can have one condition: "while <reserve> is below its goal, fill
  N%". N is a whole percentage from 0 to 99, so 0 pauses the pot. While
  the condition holds, Autofill and Fill all propose N% of the amount. A
  month's own amount is reduced the same way, and Save up to keeps its
  maximum.
- **Checked at the month before.** The condition looks at the reserve's
  total at the end of the month before the filled month, like Top up to
  and Save up to look at the pot's balance. A reserve that is filled back
  up lifts the condition from the next month on.
- **Visible on the Budgets page.** The pot's caption says it is reduced
  and why, such as "Top up to €200 (50%) · Buffer below goal". The sheet
  edits the condition. The headline doesn't change.
- **Forecast and plans.**
  - The forecast spreads the reduced amount for later months while the
    reserve is below its goal today.
  - Year plans keep counting the full amount, since a plan is the
    intention.
- **Without its reserve.** When the reserve is unmarked or removed, the
  condition goes away and the rule fills its full amount again. The sheet
  of the reserve warns about the pots that depend on it before it is
  unmarked.
- Conditions survive a backup. MCP's month's budget reports them.

Out of scope:
- Conditions on anything other than a reserve below its goal, such as
  To assign, free money or another pot's balance.
- More than one condition per rule, or a condition that raises an amount.
- Bills, loan, Yearly and By date rules. Their amounts are commitments,
  not spending money.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities
- `fill-rules`: a condition on a reserve, what it proposes, when it is
  checked, and what happens without its reserve.
- `budget-overview`: editing the condition in the budget sheet, the row
  caption while reduced, and the warning on a reserve's sheet.
- `forecasting`: later months use the reduced amount while the reserve is
  below its goal.
- `year-plans`: plans count the full amount.
- `data-backup`: conditions survive a backup.
- `mcp-server`: a month's budget returns each pot's condition and whether it
  holds.

## Impact

- **Backend:**
  - `budgets`: a condition on the category (reserve and percentage) and
    one migration.
  - `budgets/rules.py` and `envelopes.py`: the proposal is reduced when the
    condition holds.
  - `forecasting`: the reduced spread.
  - Backup and the MCP budget tool.
- **Frontend:** the condition editor in BudgetSheet/BudgetEditor, the
  caption in EnvelopeTable, and the reserve's warning.
- **Demo:** "Spending money" halves while the Buffer is below its goal.
