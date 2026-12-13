# Proposal

## Why

The household has a rule of its own: when the emergency buffer drops under
its goal, spending money is halved until the buffer is filled back up.
Today they have to remember this and change the pot's amount by hand, and
remember to change it back. `liquidity-report` gave pots a reserve mark with
a goal, so a fill rule can now look at it and do this by itself.

A UI and UX review of that work found that reserves were already too hard
to follow before this rule was added on top. The causes were:
- A buffer showed four figures: Available, the rule's maximum, a separate
  goal, and a total that included linked accounts.
- Linked off-budget accounts moved that total out of sight.
- "Free money" called the buffer free, while the household sees it as money
  they must not spend.
- The new condition arrived as a second form with its own Save.
- Captions showed a computed amount as if it were the rule.

This change adds the rule and simplifies buffers in one go.

Builds on: `liquidity-report` (archived).

## What Changes

- **A condition on a fill rule.**
  - A Top up to, Add each month or Save up to rule can have one condition:
    "while <buffer> is below its goal, fill N%". N is a whole percentage
    from 0 to 99, so 0 pauses the pot.
  - While the condition holds, Autofill and Fill all propose N% of the
    amount. A month's own amount is reduced the same way, and Save up to
    keeps its maximum.
- **Checked at the month before.** The condition looks at the buffer at the
  end of the month before the filled month, the same way Top up to and Save
  up to look at the pot's balance. A buffer that is filled back up lifts the
  condition from the next month on.
- **Buffer pots replace reserves.**
  - Any pot can be marked a **Buffer**. Its goal is its rule's maximum:
    Save up to's "up to", or Top up to's amount.
  - There is no separate goal field. A pot with another rule becomes Save
    up to when it is marked a buffer.
  - A buffer's rule can't be switched to a kind without a maximum while it
    is a buffer.
  - **Linked accounts are removed**: a buffer's total is its balance.
- **Plain names.** "Reserve" becomes **Buffer**, free money becomes **Buffer
  money**, and earmarked money becomes **Planned money**. This applies on
  the Budgets page, in Reports' Liquidity view, in the Overview and in MCP.
- **The condition lives in the rule editor.**
  - The editor has one optional line: "While [buffer] is below its goal,
    fill [Half / A quarter / Nothing / N%]".
  - It is saved with the rule's own Save.
  - The line is only offered when the household has another buffer.
- **Rows say what's going on at a glance.**
  - A row's caption shows only the rule, with its full amount, such as
    "Top up to €400 · halved while Emergency budget is below goal".
  - Labels beside the name show a pot's state: "Buffer", "€3,000 below
    goal", and "Halved", "Paused" or "N%".
  - The reduced amount appears in the sheet's proposal line.
- **Needs a look** lists a buffer below its goal while it makes other pots
  fill less, such as "Emergency budget €3,000 below goal · Spending money
  halved".
- **Forecast and plans.**
  - The forecast spreads the reduced amount for later months while the
    buffer is below its goal today.
  - Year plans keep counting the full amount, since a plan is the
    intention.
- **Without its buffer.** When the buffer is unmarked or removed, the
  condition goes away and the rule fills its full amount again. Unmarking
  a buffer that other pots depend on asks first.
- Conditions and buffers survive a backup. MCP's month's budget reports
  them.

Out of scope:
- Conditions on anything other than a buffer below its goal, such as To
  assign, buffer money or another pot's balance.
- More than one condition per rule, or a condition that raises an amount.
- Bills, loan, Yearly and By date rules. Their amounts are commitments, not
  spending money.
- One Save for the whole budget sheet, and a sticky sheet header on phones.
  These apply to every sheet, not only buffers, and get their own issue.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities
- `fill-rules`: a condition on a buffer, what it proposes, when it is
  checked, and what happens without its buffer.
- `envelopes`: buffer pots, whose goal is their rule's maximum. Linked
  accounts are removed. Buffer money and planned money replace free and
  earmarked money.
- `budget-overview`:
  - marking a buffer;
  - the condition in the rule editor;
  - captions and state labels on rows;
  - the warning before unmarking a buffer;
  - the buffer item in Needs a look.
- `overview`: the buffer item in Needs attention, and buffer money falling.
- `liquidity-report`: buffer money and planned money, and buffers without
  linked accounts.
- `forecasting`: later months use the reduced amount while the buffer is
  below its goal.
- `year-plans`: plans count the full amount and mention the condition.
- `data-backup`: buffers and conditions survive a backup, and linked
  accounts are no longer kept.
- `mcp-server`: a month's budget returns buffers, buffer money and each
  pot's condition.

## Impact

- **Backend:**
  - `budgets`: a condition on the category (buffer and percentage). One
    migration drops reserve goals and linked accounts, and unmarks
    reserves whose rule has no maximum.
  - `budgets/rules.py` and `envelopes.py`: the proposal is reduced when the
    condition holds, and a buffer's goal comes from its rule.
  - `forecasting`: the reduced spread.
  - `reports`: the Liquidity view uses the new names and has no linked
    accounts.
  - Backup, Needs attention and the MCP budget tool.
- **Frontend:**
  - the condition line in BudgetEditor;
  - the Buffer toggle in PotSettings;
  - captions and labels in EnvelopeTable;
  - the buffer's warning;
  - new names in LiquidityView and the Overview.
- **Demo:** "Spending money" halves while the Buffer is below its goal, with
  no bond linked.
