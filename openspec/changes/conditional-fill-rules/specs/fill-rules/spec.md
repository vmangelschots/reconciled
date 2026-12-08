# Spec Delta

## ADDED Requirements

### Requirement: A condition on a reserve
A Top up to, Add each month or Save up to rule SHALL be able to have one
condition: while a chosen reserve is below its goal, fill a whole percentage
from 0 to 99 of the amount. Other rules SHALL NOT have a condition. A pot
SHALL NOT be conditioned on itself.

#### Scenario: Halving spending money
- **WHEN** "Spending money" tops up to 400.00 with the condition "while
  Buffer is below its goal, fill 50%"
- **THEN** the rule is saved with that condition

#### Scenario: Not on a bill
- **WHEN** the user tries to add a condition to "Streaming", a Bills pot
- **THEN** the system rejects it

#### Scenario: Not on itself
- **WHEN** the user tries to condition "Buffer" on "Buffer"
- **THEN** the system rejects it

### Requirement: What a condition proposes
While its condition holds, a rule SHALL propose as if its amount, and a
month's own amount, were the percentage of it, rounded up to the cent. Save
up to SHALL keep its maximum. When the condition doesn't hold, the rule
SHALL propose as without it.

#### Scenario: Top up to at half
- **WHEN** "Spending money" tops up to 400.00 at 50% while Buffer is below
  its goal, Buffer is below it, and the pot ended the month before with
  50.00
- **THEN** the proposal is 150.00

#### Scenario: Add each month paused
- **WHEN** "Hobbies" adds 100.00 a month at 0% while Buffer is below its
  goal, and Buffer is below it
- **THEN** the proposal is 0.00

#### Scenario: Save up to keeps its maximum
- **WHEN** "Holiday" saves 300.00 a month up to 2,000.00 at 50%, holds
  1,900.00, and the condition holds
- **THEN** the proposal is 100.00

#### Scenario: A December amount
- **WHEN** "Spending money" has 600.00 for December only and the condition
  holds at 50%
- **THEN** December tops up to 300.00

#### Scenario: The reserve is full
- **WHEN** Buffer is at its goal
- **THEN** "Spending money" proposes as it would without the condition

### Requirement: A condition is checked at the month before
A condition SHALL hold for a month when the reserve's total at the end of the
month before was below its goal. In the start month it SHALL use the total
on the day before the start month.

#### Scenario: Buffer drops in March
- **WHEN** a 3,200.00 repair in March leaves Buffer below its goal at the
  end of March
- **THEN** April's and later proposals are halved, and March's are not

#### Scenario: Filled back up
- **WHEN** Buffer is back at its goal at the end of June
- **THEN** July's proposal for "Spending money" is the full amount again

### Requirement: A condition without its reserve
When the reserve of a condition is unmarked as a reserve or its category is
deleted, the condition SHALL be removed and the rule SHALL propose its full
amount again. Fills made while it held SHALL stay.

#### Scenario: Buffer is unmarked
- **WHEN** "Spending money" is halved while Buffer is below its goal and the
  user unmarks Buffer as a reserve
- **THEN** "Spending money" has no condition and proposes 400.00 from then
  on, and its earlier fills stay
