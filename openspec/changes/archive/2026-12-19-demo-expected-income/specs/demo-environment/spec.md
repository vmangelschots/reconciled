# Spec Delta

## MODIFIED Requirements

### Requirement: Demo data looks like a real household

The demo household SHALL hold about four months of transactions, up to the day
the command runs, for a fictional family: income each month, bills paid around
their day, everyday spending whose amounts vary, and moves between the
household's own accounts. It SHALL show linked transfers, a split transaction,
a tab with money lent and repaid, loan installments matched to the loan's
schedule, recent transactions waiting in Review, and expected income for its
salaries and child benefit.

#### Scenario: Months of history
- **WHEN** the demo household has been seeded
- **THEN** each of the four months before the current one has salary income,
  paid bills and grocery spending, and the current month has transactions up
  to today and none after it

#### Scenario: Spending varies
- **WHEN** the grocery transactions of the seeded months are listed
- **THEN** they come from several shops and their amounts are not all the same

#### Scenario: Features have something to show
- **WHEN** the demo household has been seeded
- **THEN** it has at least one transfer between two of its accounts, one split
  transaction, one tab with an open balance, a loan whose due installments are
  matched to payments, and at least one transaction waiting in Review

#### Scenario: Income is expected in the forecast
- **WHEN** the demo household has been seeded
- **THEN** its salaries and child benefit are expected items, the forecast
  counts income as expected, and an item that already came this month is
  not expected again until next month
