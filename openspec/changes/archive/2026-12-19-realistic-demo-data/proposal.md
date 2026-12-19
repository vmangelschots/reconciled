# Proposal

Issue: #97

## Why

The demo household at reconciled-test has about ten transactions, three bills
and a handful of pots. It proves the seed works, but it does not look like a
household: Overview, Reports, the Forecast and Review are nearly empty, and
features such as transfers, splits, tabs, a credit card or a loan that is
actually being paid never show up. Anyone clicking through the demo (or the
developer checking a change in the running app) sees too little to judge the
app by.

## What Changes

- **A fictional family with a believable budget.** The seed creates a
  two-parent Belgian household with two children: a joint current account, a
  second current account for daily spending, a savings account, a credit card,
  a pension savings plan, the house (property) and its mortgage. The category
  tree is grouped the way a real household groups it (Food, Home & household,
  Insurance, Healthcare, Transport, Kids, Leisure, Savings, Gifts, Tabs, Income),
  with realistic rules and amounts.
- **About four months of history.** Transactions run from four months back up
  to the day the seed runs: two salaries and child benefit, every bill on its
  day, weekly groceries at varying amounts, takeaway, fuel and charging,
  pharmacy, clothing, school costs, an occasional restaurant, and the
  household's own moves (to savings, to the daily account, paying off the
  credit card). Amounts vary from month to month instead of repeating.
- **Features visible from the first click.** The seed includes linked
  transfers between own accounts, a supermarket receipt split over two
  categories, a tab with money lent and partly repaid, mortgage installments
  matched to the loan schedule, and a few recent transactions with a guessed
  or no category waiting in Review.
- **The envelope cases stay.** Every pot kind the spec requires is still
  there (Top up to, Add each month, Yearly, By date, Save up to with a buffer
  and a condition, pots without a rule under a grouping parent, Income),
  filled each month since the start month, with exactly one pot below zero.
- **Nothing real.** People, employers, landlords, shops with a personal link,
  account numbers and amounts are made up. Only national chains and services
  (supermarkets, telecom, streaming, insurers) appear by name.
- The seed stays deterministic: the same day gives the same household, so
  tests can rely on it.

Out of scope: changing the demo login, the daily reset schedule or the
demo environment's deployment; demo data for a second household.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `demo-environment`: "Demo data can be seeded on demand" now describes a
  realistic, fictional household with about four months of history,
  transfers, a split, a tab, a credit card, a paid loan and items in Review,
  and requires the data to be deterministic and fictional.

## Impact

- `backend/core/management/commands/seed_demo.py`: rewritten, data split into
  readable tables.
- `backend/core/tests_seed_demo.py`: expectations updated to the new
  household.
- `k8s/test/README.md` and the `run-reconciled` skill: wording about what the
  demo holds, if it names the old accounts or pots.
- No API, model or migration changes. The demo environment picks the new data
  up at its next nightly reset after the image rolls out.
