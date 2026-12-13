# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: A reserve's row`
- TO: `### Requirement: A buffer's row`

## MODIFIED Requirements

### Requirement: A buffer's row
A buffer's row SHALL show a "Buffer" label beside its name and its rule as
usual in its caption. Below its goal it SHALL add a label with the amount
below, such as "€3,200 below goal", in the secondary colour. Its Available
SHALL stay the pot's balance.

#### Scenario: At its goal
- **WHEN** "Emergency budget" saves 500.00 a month up to 10,000.00 and holds
  10,000.00
- **THEN** its row shows the "Buffer" label, its caption reads "€500 a month
  up to €10,000" and Available shows "€10,000.00"

#### Scenario: Below its goal
- **WHEN** "Emergency budget" holds 6,800.00
- **THEN** its row adds a "€3,200 below goal" label in the secondary colour

## ADDED Requirements

### Requirement: Marking a buffer in the budget sheet
A pot's budget sheet SHALL offer "Buffer", saying it is money kept aside, not
to spend, and that other pots can fill less while it is below its goal. On a
pot with Save up to or Top up to it SHALL mark the pot at once and confirm it
with a toast. On any other pot it SHALL switch the rule editor to Save up to,
and saving that rule SHALL mark the pot.

#### Scenario: Marking the emergency budget
- **WHEN** the user opens "Emergency budget", which saves 500.00 a month up
  to 10,000.00, and turns on Buffer
- **THEN** a toast confirms "Emergency budget is a buffer now" and its row
  shows the Buffer label

#### Scenario: A pot without a maximum
- **WHEN** the user opens "Gifts", which has no rule, and turns on Buffer
- **THEN** the rule editor switches to Save up to, and saving 0.00 a month up
  to 2,000.00 makes "Gifts" a buffer with a goal of 2,000.00

### Requirement: Editing a condition in the rule editor
For Top up to, Add each month and Save up to, the rule editor SHALL offer one
optional line: "While [buffer] is below its goal, fill [Half | A quarter |
Nothing | Custom]", where Custom takes a percentage from 0 to 99. It SHALL be
saved with the rule's own Save. It SHALL only be offered when the household
has a buffer other than the pot itself.

#### Scenario: Adding the condition
- **WHEN** the user opens "Spending money", picks "Emergency budget" and
  Half, and saves the rule
- **THEN** a toast confirms it and the row's caption mentions the condition

#### Scenario: A custom percentage
- **WHEN** the user picks Custom and enters 75
- **THEN** the rule is saved to fill 75% while the buffer is below its goal

#### Scenario: No other buffer
- **WHEN** the household has no buffer, or only the pot itself is one
- **THEN** the rule editor doesn't offer the line

### Requirement: A conditioned pot's caption and label
A pot with a condition SHALL keep its full amount in its caption and add
"halved", "paused" or "N%" with "while <buffer> is below goal". While the
condition holds in the viewed month, its row SHALL show a "Halved", "Paused"
or "N%" label in the secondary colour, and its sheet's proposal line SHALL
add the same word.

#### Scenario: Halved
- **WHEN** "Spending money" tops up to 400.00 at 50% and Emergency budget was
  below its goal at the end of last month
- **THEN** its caption reads "Top up to €400 · halved while Emergency budget
  is below goal", its row shows a "Halved" label, and its sheet says
  "Proposal for December: €200 (halved)"

#### Scenario: Not halved
- **WHEN** Emergency budget was at its goal
- **THEN** its caption reads the same, without the label

#### Scenario: Paused
- **WHEN** "Hobbies" fills 0% while Emergency budget is below goal, and it
  is
- **THEN** its caption reads "Adds €100 a month · paused while Emergency
  budget is below goal" and its row shows a "Paused" label

### Requirement: Unmarking a buffer that others depend on
When pots have a condition on a buffer, unmarking it in its sheet SHALL first
list those pots and say they will no longer fill less and their condition is
removed, with Unmark and Cancel.

#### Scenario: Two pots depend on Emergency budget
- **WHEN** "Spending money" and "Hobbies" have a condition on Emergency
  budget and the user turns off Buffer in its sheet
- **THEN** a dialog says "Hobbies and Spending money will no longer fill
  less; their condition is removed", and only Unmark removes the buffer and
  the conditions

#### Scenario: One pot
- **WHEN** only "Spending money" depends on Emergency budget
- **THEN** the dialog says "Spending money will no longer fill less; its
  condition is removed"

## REMOVED Requirements

### Requirement: Marking a reserve in the budget sheet
**Reason**: Replaced by buffers: a buffer's goal is its rule's maximum, there are no linked accounts, and the names say what the money is for.
**Migration**: See "Marking a buffer in the budget sheet".
