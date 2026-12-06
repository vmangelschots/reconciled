# Spec Delta

## MODIFIED Requirements

### Requirement: Monthly budgets are spread over the month
For each Top up to and Add each month pot, the forecast SHALL spread its
Available at the end of today, never below zero, evenly over the current
month's days after today. A later month SHALL spread the rule's amount for
that month, its own amount when it has one, over all its days. Save up to
and Manual pots SHALL NOT be spread.

#### Scenario: Groceries this month
- **WHEN** it is 12 November and "Groceries" has 220.00 available
- **THEN** the forecast takes 220.00 spread over 13 to 30 November, about
  12.22 a day

#### Scenario: Over the limit
- **WHEN** "Groceries" is at -50.00
- **THEN** nothing more is taken for it in November

#### Scenario: Next month
- **WHEN** "Groceries" tops up to 1,000.00 for December only
- **THEN** the forecast takes 1,000.00 spread over 1 to 31 December

#### Scenario: A cap inside a parent
- **WHEN** "Food" has a pot that tops up to 900.00, and its subcategory
  "Takeaway" has none
- **THEN** only "Food" is spread

#### Scenario: Saving for electricity
- **WHEN** "Electricity" saves 300.00 a month up to 1,600.00
- **THEN** nothing is taken for it

### Requirement: Yearly targets are forecast on their due date
A By date pot SHALL be an outflow on its due date, when that date is after
today and within the horizon, of its amount minus what it spent since its
previous due date. Nothing SHALL be forecast when that is zero or less.

#### Scenario: Car insurance
- **WHEN** "Car insurance" is 640.00 due on 15 January and nothing was
  paid since last year's due date
- **THEN** the forecast takes 640.00 on 15 January

#### Scenario: Partly paid
- **WHEN** "Car insurance" is 640.00 due on 15 November and 200.00 was
  already paid since last year's due date
- **THEN** the forecast takes 440.00 on 15 November

### Requirement: The forecast says what it counts
Under the figures, the page SHALL say what the forecast counts: "Bills,
loans, pots and expected items. Spending without a pot isn't included." It
SHALL show the Overview's stale-import line when an active account of the
pot was last imported more than 7 days ago or never.

#### Scenario: A stale account
- **WHEN** "Crelan" was last imported 12 days ago
- **THEN** Forecast says "Crelan: last import 12 days ago" in the warning
  colour

## REMOVED Requirements

### Requirement: Bills inside a budgeted parent are not counted twice
**Reason**: A subcategory can't have a pot, Bills included, while its
parent has one. A parent's pot never covers a Bills pot.
**Migration**: None.
