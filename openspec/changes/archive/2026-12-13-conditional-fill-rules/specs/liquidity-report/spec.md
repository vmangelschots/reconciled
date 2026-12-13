# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Where free money is heading`
- TO: `### Requirement: Where buffer money is heading`

## MODIFIED Requirements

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

## ADDED Requirements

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

## REMOVED Requirements

### Requirement: Free money per month end
**Reason**: Free and earmarked money are now buffer and planned money; the figures are the same.
**Migration**: See "Buffer money per month end".

### Requirement: The trend of free money
**Reason**: Free money is now buffer money; the figures are the same.
**Migration**: See "The trend of buffer money".

### Requirement: Reserves in the free money section
**Reason**: Reserves are buffers now, without linked accounts or a separate goal.
**Migration**: See "Buffers in the buffer money section".
