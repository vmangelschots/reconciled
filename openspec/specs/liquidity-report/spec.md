# liquidity-report Specification

## Purpose

The Liquidity view on Reports answers three questions about the household's
money: is net worth growing, is there enough free liquid money, and does the
year's fill plan fit the income.

## Requirements

### Requirement: The Liquidity view
The Reports page SHALL offer a Liquidity view beside Spending and In vs out.
It SHALL show three sections in this order: "Net worth", "Buffer money" and
"This year's plan". The first two SHALL follow the report's period. The
third SHALL follow the current year.

#### Scenario: Opening the view
- **WHEN** the user opens Reports and chooses Liquidity
- **THEN** the page shows the Net worth, Buffer money and This year's plan
  sections, in that order

#### Scenario: Following the period
- **WHEN** the user switches the report to Last year
- **THEN** Net worth and Buffer money show January to December of last
  year, and This year's plan still shows the current year

### Requirement: Net worth per month end
The Net worth section SHALL show net worth at each month end of the period,
or today for the current month, in history's figures. For each month it
SHALL show the change since the month end before.

#### Scenario: A rising year
- **WHEN** net worth was 110,000.00 at the end of February and 111,240.00
  at the end of March
- **THEN** March shows 111,240.00 and "+€1,240"

#### Scenario: The current month
- **WHEN** the period ends in the current month
- **THEN** that month shows today's net worth and its change so far

### Requirement: Where the change came from
Each month's net worth change SHALL be split by tier: Liquid (Everyday and
Savings), Investments, Property and Loans. The parts SHALL add up to the
change. A change in Loans SHALL be worded as principal paid when the loan
balance came down.

#### Scenario: Saving and paying off
- **WHEN** in March liquid money rose 300.00, investments rose 490.00 and
  the mortgage came down 450.97
- **THEN** March's change of +€1,240.97 shows Liquid +€300.00, Investments
  +€490.00 and Loans "€450.97 principal paid"

#### Scenario: Spending a saved-up pot
- **WHEN** liquid money fell 1,200.00 in March because "Electricity" paid
  its yearly settlement, and nothing else changed
- **THEN** March shows Liquid -€1,200.00, and the Buffer money section shows
  buffer money unchanged for March

### Requirement: Saving in the net worth section
For each month the Net worth section SHALL show what went into saving: money
out in categories marked "Counts as saving" and the principal of matched loan
installments, as in the dashboard's saving share.

#### Scenario: Pension and mortgage
- **WHEN** in March 150.00 went to "Pension", which counts as saving, and a
  matched mortgage installment paid 450.97 principal
- **THEN** March shows "€600.97 into saving"

### Requirement: The plan against income
This year's plan SHALL show, for each month of the current year, the
current plan's income and its planned fills as the year plan counts them,
and their difference. A month whose planned fills exceed its income SHALL be
marked. The section SHALL link to the year plan.

#### Scenario: A month that takes more than comes in
- **WHEN** the current plan has 3,200.00 income a month, 2,900.00 planned
  fills a month and 1,200.00 extra for "Car insurance" in March
- **THEN** March shows 3,200.00 in, 4,100.00 planned and "-€900.00",
  marked, and the other months show "+€300.00"

### Requirement: Where buffer money is heading
This year's plan SHALL say where buffer money is heading by year end if the
plan holds: today's buffer money plus, for each month after this one, the
plan's income minus its planned fills, plus this month's income still to
come minus its fills still to make.

#### Scenario: Heading down
- **WHEN** buffer money is 16,000.00 in October, the plan fills 500.00 more
  than its income in November and in December, and October is fully filled
  and its income is in
- **THEN** the section says "Buffer money heading to €15,000 by December"

#### Scenario: Heading up
- **WHEN** buffer money is 16,000.00 and the remaining months plan 300.00
  more income than fills in each of two months
- **THEN** the section says "Buffer money heading to €16,600 by December"

### Requirement: A plan without income
When the current year's plan has no income lines, This year's plan SHALL
show the planned fills per month and say that adding income to the year plan
shows whether the plan fits, linking to it.

#### Scenario: No income lines
- **WHEN** the 2027 plan has budgets but no income lines
- **THEN** the section lists the planned fills and says "Add your income to
  the 2027 plan to see if it fits", linking to the plan

### Requirement: Liquidity before envelopes
Without a start month, the Liquidity view SHALL show the Net worth section,
and say in place of the other two that buffer money and the plan need
envelopes, linking to Budgets to start them.

#### Scenario: No start month
- **WHEN** the household hasn't started envelopes
- **THEN** the view shows net worth per month end and "Start envelopes to
  see your buffer money and plan", linking to Budgets

### Requirement: Liquidity on a phone
On a phone the three sections SHALL stack, each chart SHALL fit the width
without sideways scrolling, and month tables SHALL show the most recent
month first.

#### Scenario: Narrow screen
- **WHEN** the user opens the Liquidity view at 390 pixels wide
- **THEN** the sections stack, nothing scrolls sideways, and the Buffer
  money table starts with the latest month end

### Requirement: Buffer money per month end
The Buffer money section SHALL show, for each month end of the period from
the start month on, the budget money split into planned, buffer and waiting
money, as the envelopes define them. Months before the start month SHALL be
left out, saying envelopes start in the start month.

#### Scenario: Planned and buffer money
- **WHEN** at the end of March the budget money is 22,000.00, non-buffer
  pots hold 6,000.00, nothing waits, To assign is 2,000.00 and the buffer
  "Emergency budget" holds 14,000.00
- **THEN** March shows €6,000.00 planned and €16,000.00 buffer money

#### Scenario: Before the start
- **WHEN** the start month is January 2027 and the period is last 12 months
  ending in March 2027
- **THEN** only January to March are shown, with "Envelopes start in
  January 2027"

### Requirement: The trend of buffer money
The Buffer money section SHALL chart buffer money and planned money per
month end, and SHALL say how buffer money changed over the period. A fall
over the period SHALL use the secondary colour, never critical.

#### Scenario: Buffer money holds while pots pay out
- **WHEN** buffer money was 16,000.00 at the end of January and 16,100.00 at
  the end of March, while planned money fell from 6,000.00 to 4,800.00
- **THEN** the section says "Buffer money +€100 since January"

#### Scenario: Buffer money slides
- **WHEN** buffer money fell from 16,000.00 to 14,500.00 between January and
  March
- **THEN** the section says "Buffer money -€1,500 since January" in the
  secondary colour

### Requirement: Buffers in the buffer money section
The Buffer money section SHALL list each buffer with its balance, its goal
and whether it is below its goal, as the envelopes define them.

#### Scenario: At its goal
- **WHEN** "Emergency budget" holds 10,000.00 and saves up to 10,000.00
- **THEN** the section lists "Emergency budget €10,000 of €10,000"

#### Scenario: Below its goal
- **WHEN** "Emergency budget" holds 6,800.00
- **THEN** the section lists "Emergency budget €6,800 of €10,000 · €3,200
  below goal"
