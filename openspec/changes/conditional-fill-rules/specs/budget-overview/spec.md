# Spec Delta

## ADDED Requirements

### Requirement: Editing a condition in the budget sheet
For Top up to, Add each month and Save up to, the rule editor SHALL offer
"Fill less while a reserve is below its goal", with a reserve to choose and
a percentage, 50% by default. Without a reserve in the household it SHALL
say that a condition needs a reserve and link to how to mark one.

#### Scenario: Adding the condition
- **WHEN** the user opens "Spending money", turns on "Fill less while a
  reserve is below its goal", picks "Buffer", keeps 50% and saves
- **THEN** a toast confirms it and the row's caption mentions the
  condition

#### Scenario: No reserve yet
- **WHEN** the household has no reserve and the user opens "Spending money"
- **THEN** the editor says "Mark a pot as a reserve to fill less while it's
  below its goal"

### Requirement: A reduced pot's caption
A pot whose condition holds in the viewed month SHALL show its reduced
amount and the percentage in its caption, with the reserve below its goal,
such as "Top up to €200 (50%) · Buffer below goal". When the condition
doesn't hold the caption SHALL show the full amount and "50% while Buffer is
below goal" in the muted colour.

#### Scenario: Halved
- **WHEN** "Spending money" tops up to 400.00 at 50% and Buffer was below
  its goal at the end of last month
- **THEN** its caption reads "Top up to €200 (50%) · Buffer below goal"

#### Scenario: Not halved
- **WHEN** Buffer was at its goal
- **THEN** its caption reads "Top up to €400 · 50% while Buffer is below
  goal"

### Requirement: Unmarking a reserve that others depend on
When pots have a condition on a reserve, unmarking it in its sheet SHALL
first list those pots and say they will fill their full amount again, with
Unmark and Cancel.

#### Scenario: Two pots depend on Buffer
- **WHEN** "Spending money" and "Hobbies" have a condition on Buffer and the
  user turns off Reserve in Buffer's sheet and saves
- **THEN** a dialog says "Spending money and Hobbies will fill their full
  amount again", and only Unmark removes the reserve and the conditions
