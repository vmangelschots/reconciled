# Spec Delta

## ADDED Requirements

### Requirement: Marking a reserve in the budget sheet
A pot's budget sheet SHALL offer "Reserve" with a goal and the accounts it
counts toward its total, chosen from accounts outside the budget. The sheet
SHALL say that a reserve's money counts as free money. Saving SHALL confirm
it with a toast.

#### Scenario: Making the buffer a reserve
- **WHEN** the user opens "Buffer", turns on Reserve, enters 20,000.00 as
  its goal, picks "Bond 2027" and saves
- **THEN** a toast confirms "Buffer is a reserve now" and its row shows its
  total against its goal

#### Scenario: Only off-budget accounts to pick
- **WHEN** the household has "Crelan" (checking), "Spaarrekening" (savings)
  and "Bond 2027" (investment)
- **THEN** the reserve's account list offers only "Bond 2027"

### Requirement: A reserve's row
A reserve's row SHALL show its rule as usual, with "Reserve" and its total
against its goal in its caption, such as "Reserve · €20,000 of €20,000".
Below its goal the caption SHALL add the amount below in the secondary
colour. Its Available SHALL stay the pot's own balance.

#### Scenario: At its goal
- **WHEN** "Buffer" saves 500.00 a month up to 10,000.00, holds 10,000.00
  and "Bond 2027" is worth 10,000.00, against a 20,000.00 goal
- **THEN** its caption reads "€500 a month up to €10,000 · Reserve · €20,000
  of €20,000" and Available shows "€10,000.00"

#### Scenario: Below its goal
- **WHEN** "Buffer" holds 6,800.00 with the same bond and goal
- **THEN** its caption adds "€3,200 below goal" in the secondary colour

### Requirement: Marking a category as saving
A category's budget sheet SHALL offer "Counts as saving", for money out that
builds wealth rather than being spent, such as pension contributions. A loan's
payment category SHALL instead say that its installments' principal counts
as saving, without the toggle.

#### Scenario: Pension
- **WHEN** the user opens "Pension", turns on Counts as saving and saves
- **THEN** a toast confirms it, and Reports counts its money out as saving

#### Scenario: The mortgage payment category
- **WHEN** the user opens "Housing / Mortgage", the payment category of
  "Mortgage"
- **THEN** the sheet says "The principal of Mortgage's installments counts
  as saving" and offers no toggle
