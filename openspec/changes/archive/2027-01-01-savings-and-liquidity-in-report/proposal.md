# Proposal

Issue: #111

## Why

The profit and loss calls everything that leaves an account an expense, so a
pension contribution or the principal of a mortgage payment lowers the savings
rate, although both build wealth. In vs out and the Liquidity view already
count them as saving. The report should say both what was saved and what
happened to the money that is free to use.

## What Changes

- Saved counts Net plus what went into saving: money out in categories that
  count as saving, and the principal of matched loan installments. The savings
  rate becomes Saved as a share of income.
- The table closes with Net, Into saving, Saved (with its share of income) and
  Liquidity. Into saving is left out when the period has none.
- Liquidity is how much the Everyday and Savings accounts together went up or
  down, the same figure as Liquid in the Liquidity view. It also drops when
  money moves to investments, which Net doesn't show.
- The line at the top becomes "Spent €3,100 · Income €4,000 · Saved 38% ·
  Liquidity +€700".
- Expenses stay as they are: pension and mortgage payments remain in their
  categories, so the table still adds up.

Out of scope: the year plan's "left to assign" share, In vs out, and the
Liquidity view.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `spending-report`: the rows closing the table, what the savings rate counts,
  and the period summary.

## Impact

- Backend: `reports/report.py`, which adds figures to
  `GET /api/reports/spending/` and changes what `savings_rate` holds. The MCP
  spending report tool returns the same body, so it follows.
- Frontend: `SpendingTable.jsx` and the summary in `ReportsPage.jsx`.
- No model changes or migrations. Past periods show higher savings rates
  wherever there was saving among the expenses.
