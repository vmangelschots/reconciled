# Spec Delta

## ADDED Requirements

### Requirement: A condition on a buffer
A Top up to, Add each month or Save up to rule SHALL be able to have one
condition: while a chosen buffer is below its goal, fill a whole percentage
from 0 to 99 of the amount. Other rules SHALL NOT have a condition. A pot
SHALL NOT be conditioned on itself. Switching the rule to another kind SHALL
remove the condition.

#### Scenario: Halving spending money
- **WHEN** "Spending money" tops up to 400.00 with the condition "while
  Emergency budget is below its goal, fill 50%"
- **THEN** the rule is saved with that condition

#### Scenario: Not on a bill
- **WHEN** the user tries to add a condition to "Streaming", a Bills pot
- **THEN** the system rejects it

#### Scenario: Not on itself
- **WHEN** the user tries to condition "Emergency budget" on itself
- **THEN** the system rejects it

#### Scenario: Only on a buffer
- **WHEN** the user tries to condition "Spending money" on "Hobbies", which
  isn't a buffer
- **THEN** the system rejects it

#### Scenario: Another kind
- **WHEN** "Spending money" has a condition and is switched to Add each month
- **THEN** it has no condition

### Requirement: What a condition proposes
While its condition holds, a rule SHALL propose as if its amount, and a
month's own amount, were the percentage of it, rounded up to the cent. Save
up to SHALL keep its maximum. When the condition doesn't hold, the rule
SHALL propose as without it. The rule's own amount SHALL stay unchanged.

#### Scenario: Top up to at half
- **WHEN** "Spending money" tops up to 400.00 at 50% while Emergency budget
  is below its goal, it is below it, and the pot ended the month before
  with 50.00
- **THEN** the proposal is 150.00, and the rule still tops up to 400.00

#### Scenario: Add each month paused
- **WHEN** "Hobbies" adds 100.00 a month at 0% while Emergency budget is
  below its goal, and it is below it
- **THEN** the proposal is 0.00

#### Scenario: Save up to keeps its maximum
- **WHEN** "Holiday" saves 300.00 a month up to 2,000.00 at 50%, holds
  1,900.00, and the condition holds
- **THEN** the proposal is 100.00

#### Scenario: A December amount
- **WHEN** "Spending money" has 600.00 for December only and the condition
  holds at 50%
- **THEN** December tops up to 300.00

#### Scenario: The buffer is full
- **WHEN** Emergency budget is at its goal
- **THEN** "Spending money" proposes as it would without the condition

### Requirement: A condition is checked at the month before
A condition SHALL hold for a month when the buffer's balance at the end of
the month before was below its goal in that month. In the start month it
SHALL use the day before the start month, when pots hold nothing.

#### Scenario: Emergency budget drops in March
- **WHEN** a 3,200.00 repair in March leaves Emergency budget below its goal
  at the end of March
- **THEN** April's and later proposals are halved, and March's are not

#### Scenario: Filled back up
- **WHEN** Emergency budget is back at its goal at the end of June
- **THEN** July's proposal for "Spending money" is the full amount again

### Requirement: A condition without its buffer
When the buffer of a condition is unmarked or its category is deleted, the
condition SHALL be removed and the rule SHALL propose its full amount again.
Fills made while it held SHALL stay.

#### Scenario: Emergency budget is unmarked
- **WHEN** "Spending money" is halved while Emergency budget is below its
  goal and the user unmarks Emergency budget as a buffer
- **THEN** "Spending money" has no condition and proposes 400.00 from then
  on, and its earlier fills stay
