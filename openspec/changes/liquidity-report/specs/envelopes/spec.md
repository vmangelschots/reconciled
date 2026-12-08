# Spec Delta

## ADDED Requirements

### Requirement: Reserve pots
A pot SHALL be markable as a reserve, with a goal above zero. A reserve keeps
its rule, fills and balance like any pot. Income categories and pots inside
a covering parent's subcategories SHALL NOT be reserves. Unmarking a reserve
SHALL keep its fills and balance and drop its goal and links.

#### Scenario: The household buffer
- **WHEN** the user marks "Buffer", which saves 500.00 a month up to
  10,000.00, as a reserve with a goal of 20,000.00
- **THEN** "Buffer" is a reserve and still proposes 500.00 a month until it
  holds 10,000.00

#### Scenario: Unmarking
- **WHEN** the user unmarks "Buffer" as a reserve
- **THEN** it keeps its rule, fills and balance, and has no goal or linked
  accounts

#### Scenario: Income can't be a reserve
- **WHEN** the user tries to mark "Salary", an Income category, as a reserve
- **THEN** the system rejects it

### Requirement: A reserve's linked accounts
A reserve SHALL be linkable to active accounts outside the budget accounts,
such as Investments. A reserve's total SHALL be its balance plus the linked
accounts' balances. An account SHALL be linked to one reserve at most.
Archiving a linked account SHALL drop the link.

#### Scenario: A bond counts toward the buffer
- **WHEN** "Buffer" holds 10,000.00 and is linked to "Bond 2027", an
  investment account worth 10,000.00
- **THEN** the Buffer's total is 20,000.00

#### Scenario: A budget account can't be linked
- **WHEN** the user tries to link "Spaarrekening" (savings) to "Buffer"
- **THEN** the system rejects it, since its money is already in the budget

#### Scenario: The bond matures
- **WHEN** "Bond 2027" pays out 10,200.00 into "Spaarrekening" as an
  external transfer and the bond account is archived
- **THEN** the 10,200.00 is in To assign, the link is gone and the Buffer's
  total is its balance until the user fills it

### Requirement: A reserve below its goal
A reserve SHALL be below its goal while its total at the end of the viewed
month, or today in the current month, is under the goal. The amount below
SHALL be the goal minus the total.

#### Scenario: After a big repair
- **WHEN** 3,200.00 was spent from "Buffer", leaving it at 6,800.00 with
  "Bond 2027" at 10,000.00 and a goal of 20,000.00
- **THEN** "Buffer" is 3,200.00 below its goal

#### Scenario: Back at the goal
- **WHEN** "Buffer" is filled back up to 10,000.00
- **THEN** it is no longer below its goal

### Requirement: Free money
Free money at a date SHALL be the budget money minus what the non-reserve
pots hold above zero and minus the money waiting for a category. Earmarked
money SHALL be what the non-reserve pots hold above zero. A pot below zero
SHALL lower free money.

#### Scenario: Reserves are free
- **WHEN** the budget money is 22,000.00, non-reserve pots hold 6,000.00,
  "Buffer" holds 14,000.00, nothing waits, and To assign is 2,000.00
- **THEN** free money is 16,000.00 and earmarked money 6,000.00

#### Scenario: A pot below zero
- **WHEN** in the same month "Medical" goes to -120.00
- **THEN** free money is 15,880.00

#### Scenario: Paying out of a pot
- **WHEN** "Electricity" pays 1,200.00 out of the 1,200.00 it held
- **THEN** budget money and earmarked money both fall 1,200.00 and free
  money doesn't change
