# fill-rules Specification

## Purpose
Fill rules say how much each pot should get in a month, so Autofill and Fill
all can propose a month's fills. Each kind of rule follows a different
way of setting money aside: a fixed amount each month, refilling to a
level, spreading a yearly amount, saving towards a date or up to a maximum,
and paying fixed bills or loan installments.

## Requirements

### Requirement: One rule per pot
Every pot SHALL have exactly one rule: Top up to, Add each month, Yearly,
By date, Save up to, Bills or No rule, the default. A loan's payment category SHALL have
the loan rule, set by its loans. A proposal SHALL never be below zero and
SHALL be rounded up to the cent. A pot's previous balance in the start month
SHALL be zero.

#### Scenario: The rule decides the proposal
- **WHEN** "Groceries" tops up to 800.00 and "Medical" adds 150.00 a month,
  and both start the month empty
- **THEN** Autofill proposes 800.00 for "Groceries" and 150.00 for "Medical"

### Requirement: Top up to
A Top up to rule SHALL have an amount. It SHALL propose the amount minus the
pot's balance at the end of the month before, so a negative balance is
covered by the proposal.

#### Scenario: Something left over
- **WHEN** "Groceries" tops up to 800.00 and ended January with 188.00
- **THEN** February's proposal is 612.00

#### Scenario: Overspent last month
- **WHEN** "Groceries" ended January at -50.00
- **THEN** February's proposal is 850.00

#### Scenario: Already full
- **WHEN** "Groceries" ended January with 900.00
- **THEN** February's proposal is 0.00

### Requirement: Add each month
An Add each month rule SHALL have an amount, and SHALL propose that amount
every month, whatever the pot's balance.

#### Scenario: Medical
- **WHEN** "Medical" adds 150.00 a month and ended January at -120.00
- **THEN** February's proposal is 150.00, and the -120.00 stays until the
  user covers it

### Requirement: Yearly
A Yearly rule SHALL have an amount per year (see the `yearly-budgets`
capability). It SHALL propose what is still unfilled of the year's amount:
the amount minus the pot's fills in the year before the viewed month,
divided by the months left in the year, the viewed month included. A Move
out of the pot lowers its fills, so later proposals catch up.

#### Scenario: Even through the year
- **WHEN** "Clothing" is 1,200.00 a year and nothing was filled before
  January
- **THEN** January's proposal is 100.00

#### Scenario: Catching up after a move
- **WHEN** "Clothing" was filled 600.00 from January to June and 200.00 was
  moved out in June
- **THEN** July's proposal is 133.34, 800.00 over the six months to
  December

#### Scenario: Filled ahead
- **WHEN** "Clothing" was filled 1,200.00 by October
- **THEN** November's proposal is 0.00

### Requirement: By date
A By date rule SHALL have an amount and a due day and month every year. It
SHALL propose what the pot lacks of the amount: the amount minus its balance
at the end of the month before, divided by the months from the viewed month
through the month of the next due date, both included. After the due month,
the next year's due date SHALL count.

#### Scenario: Property tax in July
- **WHEN** "Property tax" is 400.00 due on 1 November and ended June with
  100.00
- **THEN** July's proposal is 60.00, 300.00 over July to November

#### Scenario: After it was paid
- **WHEN** "Property tax" was paid in November and ended November at 0.00
- **THEN** December's proposal is 33.34, 400.00 over December to next
  November

#### Scenario: Enough in the pot
- **WHEN** "Property tax" ended June with 450.00
- **THEN** July's proposal is 0.00

### Requirement: Save up to
A Save up to rule SHALL have an amount per month and a maximum. It SHALL
propose the amount, but no more than the maximum minus the pot's balance at
the end of the month before. The system SHALL reject a maximum below the
amount.

#### Scenario: Saving for electricity
- **WHEN** "Electricity" saves 300.00 a month up to 1,600.00 and ended May
  with 900.00
- **THEN** June's proposal is 300.00

#### Scenario: Nearly there
- **WHEN** "Electricity" ended May with 1,450.00
- **THEN** June's proposal is 150.00

#### Scenario: Paid out and saving again
- **WHEN** the yearly settlement of 1,450.00 left "Electricity" with 150.00
  at the end of June
- **THEN** July's proposal is 300.00

### Requirement: Bills and loans top up to the month's payments
A Bills rule SHALL propose the total of the bills that count in the viewed
month, minus the pot's balance at the end of the month before. A loan's
payment category SHALL do the same with the installments of its loans dated
in the viewed month.

#### Scenario: Streaming
- **WHEN** "Streaming" has 40.97 of bills in February and ended January at
  0.00
- **THEN** February's proposal is 40.97

#### Scenario: The mortgage
- **WHEN** "Mortgage"'s loans have installments of 1,150.00 in February and
  it ended January at 0.00
- **THEN** February's proposal is 1,150.00

### Requirement: No rule
A pot without a rule SHALL have no rule amount. It SHALL propose what brings
the month's Available back to zero: the month's spending minus its balance
at the end of the month before, and zero when that is below zero. Money
set aside in it SHALL stay until it is spent or moved.

#### Scenario: A pot for a project
- **WHEN** "Garden" has no rule, holds 500.00 and spent nothing this month
- **THEN** its proposal is 0.00 and Fill all leaves it as it is

#### Scenario: Covering what was spent
- **WHEN** "Gifts" has no rule, ended January at 0.00 and spent 35.00 in
  February
- **THEN** February's proposal is 35.00

#### Scenario: Partly covered by what was left
- **WHEN** "Gifts" ended January at 20.00 and spent 35.00 in February
- **THEN** February's proposal is 15.00

### Requirement: A month's own amount
A Top up to, Add each month or Save up to rule SHALL be able to have a
different amount for one month, and that month's proposal SHALL use it.

#### Scenario: December groceries
- **WHEN** "Groceries" tops up to 800.00, with 1,000.00 for December only,
  and ended November at 100.00
- **THEN** December's proposal is 900.00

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
