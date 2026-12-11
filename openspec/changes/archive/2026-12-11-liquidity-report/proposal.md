# Proposal

## Why

The pots are a means to watch two things: **is our net worth growing** and
**do we keep enough free liquid money**. Today a falling savings balance
looks the same whether a pot is paying out what it saved for (fine) or the
household is spending more than it earns (a problem). Envelopes now know
which part of the liquid money is earmarked, so the app can finally tell
those apart. It can also show whether the year's fill plan fits the income
before the free money starts to slide.

Related: #55 (how much of money out went into saving).

## What Changes

- **Reserve pots.** A pot can be marked a reserve, like the household
  buffer. A reserve has a goal. It can be linked to off-budget accounts,
  such as a 1-year bond in an Investments account. Its total is the pot's
  balance plus those accounts' values. The budget shows the total against
  the goal and marks a reserve below its goal.
- **Free money.** Free money is the budget money minus what non-reserve
  pots hold. In other words, it is To assign plus reserve pots, minus what
  waits for a category. Earmarked money is what the other pots hold.
- **A Liquidity view on Reports** with three layers:
  1. *Is our net worth growing?* Net worth per month end, and where each
     month's change came from: liquid money, investments (money put in
     and value changes), loans (principal paid) and property.
  2. *Will we keep enough free money?* Each month end's liquid money,
     split into earmarked, free and short, with the trend of free money.
  3. *Is the plan realistic?* The current year plan's income against its
     planned fills, month by month. The view also shows where free money
     is heading if the plan holds.
- **Saving in money out (#55).** A category can be marked "Counts as
  saving", for example pension. A loan's payment category counts the
  principal part of its matched installments as saving. Reports' In vs out
  shows how much of money out went into saving, and the Liquidity view
  counts it as growth.
- **Needs attention** lists free money that fell at the end of each of the
  last three finished months.

Out of scope:
- Fill rules that depend on a reserve. That is the separate change
  `conditional-fill-rules`, which builds on reserve pots.
- Forecasting free money from the cash-flow forecast. Layer 3 uses the
  plan only.
- Changing how a bond's maturity is booked. It stays an external transfer
  into To assign.

## Capabilities

### New Capabilities
- `liquidity-report`: the Liquidity view on Reports. It covers net worth
  growth and its sources, free and earmarked money per month end with its
  trend, and plan feasibility.

### Modified Capabilities
- `envelopes`: reserve pots (goal, linked accounts, total, below goal) and
  free money.
- `budget-overview`: marking a pot as a reserve and a category as saving
  in the budget sheet, and a reserve's total on its row.
- `dashboard`: the saving share in money out and in Reports' In vs out.
- `overview`: Needs attention lists free money that falls three month
  ends in a row.
- `data-backup`: reserves, their links and saving marks survive a backup.
- `mcp-server`: a month's budget returns reserve totals and free money.

## Impact

- **Backend:**
  - `budgets`: new fields on Category (reserve, goal, saving flag) and a
    link table to accounts. There is one migration.
  - `budgets/envelopes.py`: free money and reserve totals.
  - `reports`: a new liquidity endpoint, and the saving share in the
    money-in/out figures.
  - `budgets/attention.py`: the new Needs attention item.
- **Frontend:** a Liquidity view on ReportsPage, the budget sheet's
  reserve and saving settings, the reserve total on pot rows, the In vs out
  tooltip and table, and the Overview attention line.
- **MCP:** the budget tool reports reserve totals and free money.
- **Data backup and demo:** the new fields are backed up, and the demo
  seeds a buffer reserve.
