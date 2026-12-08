# Proposal

## Why

The household wants to budget with envelopes, not monthly spending limits.
A limit asks "did we spend too much this month?". An envelope asks "how
much money is set aside for this, and is it really there?". Today money
left in a budget is gone at the end of the month (or the year). Nothing
checks that the budgets add up to the money the household actually has. A
sinking fund like "save 300 a month towards the electricity bill" cannot be
expressed at all. The 2027 budget is being drawn up now, and it should be
drawn up as envelopes.

This is a change of the app's budgeting model. `openspec/config.yaml`
describes the project as "traditional category budgeting, not zero-based
envelope budgeting", and that line changes with it.

Issue: none yet. One should be created and added to the Reconciled board
before the PR.

## What Changes

- **BREAKING: Budgets become envelopes.** Every category is now a **pot**,
  except **Income** categories, whose money goes to To assign, and tabs. A pot has a balance that carries from month to month, and at the
  end of the year as well: what was filled minus what was spent. Money left
  over stays in the pot.
- **Envelopes are covered by real money.** The **budget accounts** are all
  liquid accounts, the Everyday and Savings tiers. Their money is always the
  pots plus **To assign** plus what still waits for a category. To assign is
  worked out from the balances, so it cannot drift. Money in Income
  categories and money crossing to or from a non-budget account without a
  category land in To assign. Nothing categorized spends from To assign
  directly.
- **Tabs count as money, like small accounts.** An open tab's balance is
  part of the budget money: what someone owes the household counts as
  available, and what the household owes counts against it. Lending to a
  tab or repaying one doesn't change To assign; something a tab's person
  paid for is spending from its pot without making To assign go up.
- **Filling is a month's cell.** The user goes to a month and sees each
  pot's **Filled**, **Spent** and **Available**. Typing in Filled moves money
  between that pot and To assign. A pot's menu offers **Autofill**, which
  fills the pot as its rule says, and **Move**, which moves money to another
  pot or to To assign. When moving out of a yearly pot, Move can also lower
  the yearly amount. A pot below zero also offers **Cover from…**, which
  moves money into it. **Fill all** autofills every pot of the month. A
  month can be filled ahead, for example January in late December. A cell
  takes simple sums such as `600+12`, and actions show a toast with Undo
  instead of asking first.
- **BREAKING: Budget kinds become fill rules.** "Monthly" splits into **Top
  up to** (fill until the pot holds the amount) and **Add each month**.
  **Yearly** fills what is still unfilled of the year's amount, spread over
  the months left. Taking money out of the pot makes Autofill catch up, unless
  the user lowers the amount. Yearly on a date becomes **By date**: what the
  pot still lacks, spread over the months up to the due date. New kinds are
  **Save up to**, which adds an amount each month until a maximum is reached,
  and **No rule**, the default: a pot that Fill all only tops up to zero when
  it is below zero. **Bills** and **loan** categories top
  up to that month's bills or installments. Bill matching, bill states and
  loan schedules are unchanged.
- **Negative is allowed but watched.** A pot and To assign may go below
  zero. Their negatives together are the **shortfall**. When there is a
  shortfall at two month-ends in a row, it is listed in Needs attention.
- **A parent covers its subcategories or groups them.** A covering parent is
  one pot for all of them; a grouping parent's subcategories are pots of
  their own. A parent with a rule covers. The user can make one pot or split
  it. **BREAKING:** subcategory caps go away.
- **BREAKING: Transfers split into internal and external.** An internal
  transfer runs between two budget accounts and has no category, as today. An
  external transfer runs between a budget account and an investment, property
  or loan account, and may have a category on its budget side, so it can come
  out of a pot.
- **Switching over.** The household picks a **start month**. Pots start
  empty, the existing budget becomes the rules, and each monthly budget is
  set to Top up to or Add each month on the way in. Categories that brought
  in more than they spent are suggested as Income. Spending before the start
  month is not in any pot.
- **Pace and limit warnings go away.** This covers pace markers, "ahead of
  pace", monthly and yearly "over" warnings, target tolerance and target
  states. In their place: negative pots, the shortfall, and By-date pots still
  short within 30 days of their due date. Missed bills and missed loan
  payments stay.
- The Overview's budget tile, the forecast's budget items, year plans, the
  MCP budget tool, backups and the demo data follow the new model. Year plans
  become plans of fills: their drafts edit rules and their headline compares
  planned fills with income.

Out of scope, for later changes:

- the liquidity and net-worth report: what is set aside, free and short over
  time, the trend of the free buffer, plan against income per month, a
  reserve buffer pot linked to a bond (#55 belongs here);
- conditional rules, such as halving spending money while the buffer is
  below its threshold;
- filling through MCP;
- a per-account choice of budget accounts other than by tier.

## Capabilities

### New Capabilities

- `envelopes`: covers the money model. This includes budget accounts, pots
  and their balances, To assign and money waiting for a category, fills per
  month, editing a fill, Autofill, Fill all and Move, the shortfall and its
  warning, the start month and the switch-over, and which pot a
  transaction's category spends from.
- `fill-rules`: covers the rule kinds and what Autofill proposes for each.
  These are Top up to, Add each month, Yearly, By date, Save up to, Bills,
  loan and No rule. It also covers rule amounts that change from a month on,
  and month exceptions.

### Modified Capabilities

- `budgets`: a category's budget is a pot with one fill rule. The monthly
  limit becomes the rule amount for Top up to, Add each month and Save up to.
  Every category is a pot or Income. A covering parent's pot covers its
  subcategories. Caps are removed. Removing a budget removes the rule and
  keeps the pot.
- `yearly-budgets`: the yearly and on-a-date kinds become the Yearly and By
  date fill rules. A pot's money no longer resets at the year's end. The
  start month becomes the envelopes' start month. Runway, pace, ahead of
  pace, tolerance and target states are removed.
- `bill-budgets`: a Bills or loan pot tops up to the month's bills. "Over"
  becomes a negative pot. Bills are no longer added into monthly limit
  totals. Bill matching, states, the bill bar, prompts and loan bills stay.
- `budget-overview`: the month view becomes the envelope table. It has a
  To assign and shortfall headline, Filled, Spent and Available per pot,
  the pot menu, and Fill all. The No pot row gives way to an Income row.
  Pace, override captions and the zero-amount
  note are removed.
- `overview`: the budget tile becomes an envelopes tile. Budget pace,
  category warnings and yearly warnings are replaced by negative pots, the
  shortfall and By-date pots still short.
- `forecasting`: budget items come from pots and their rules instead of
  limits left over.
- `account-transfers`: an external transfer can carry a category on its
  budget side without being unlinked.
- `year-plans`: a plan is a plan of fills. The new kinds are in drafts, the
  headline compares planned fills with income, and there are no caps.
- `mcp-server`: the month's budget tool returns pots, To assign and the
  shortfall.
- `data-backup`: a backup holds fills, the new rule kinds and Save up to
  maximums. Older backups restore with Top up to.
- `demo-environment`: the demo household budgets with envelopes.

## Impact

- **Backend `budgets`:** new `PotFill` model (category, month, amount); new
  kind values on `Category.budget_kind` (`top_up`, `add_monthly`, `save_up`,
  `manual` shown as No rule, `income`, keeping `yearly`, `target` and
  `bills`); `Category.covers_subcategories`; a maximum on
  `CategoryLimit` for Save up to; a data migration from `monthly` to
  `top_up`, removing caps; a new envelope calculation (balances, To assign,
  shortfall, proposals) that replaces the limit logic in `summary.py`,
  `month.py`, `yearly.py` and `attention.py`; fill, autofill, fill-all and
  move endpoints; `plans.py` and `apply.py` for the new kinds;
  `BudgetSettings.start_month` takes on its new meaning.
- **Backend elsewhere:** the transfer rules in `transactions` (an external
  transfer keeps its category); `forecasting` budget items; the Overview
  endpoint; the MCP budget tool; `backup/format.py`; the demo seed command.
- **Frontend:** `BudgetsPage.jsx` month view rebuilt as the envelope table,
  with a fill cell, pot menu, Move dialog, Fill all, headline and the
  start-month setup; `BudgetSheet` and `BudgetEditor` for the rule kinds;
  the Overview tile and Needs attention; `YearPlanView` and
  `PlanBudgetEditor` wording and kinds; the category picker for external
  transfers.
- **Every household on the instance switches model.** No data is lost:
  limits, yearly amounts, bills and plans become rules. Fills start empty
  from the chosen start month.
- `openspec/config.yaml`'s project context is updated to describe envelope
  budgeting.
