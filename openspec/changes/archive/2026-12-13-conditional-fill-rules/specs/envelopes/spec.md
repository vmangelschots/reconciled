# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: A reserve below its goal`
- TO: `### Requirement: A buffer below its goal`

## MODIFIED Requirements

### Requirement: A buffer below its goal
A buffer SHALL be below its goal while its balance at the end of the viewed
month, or today in the current month, is under its goal in that month. The
amount below SHALL be the goal minus the balance.

#### Scenario: After a big repair
- **WHEN** 3,200.00 was spent from "Emergency budget", which saves up to
  10,000.00, leaving it at 6,800.00
- **THEN** it is 3,200.00 below its goal

#### Scenario: Back at the goal
- **WHEN** "Emergency budget" is filled back up to 10,000.00
- **THEN** it is no longer below its goal

## ADDED Requirements

### Requirement: Buffer pots
A pot SHALL be markable as a buffer, like the household's emergency money:
money kept aside rather than spent. A buffer's rule SHALL be Save up to or
Top up to, and its goal SHALL be that rule's maximum in the month: Save up
to's "up to" or Top up to's amount. A buffer keeps its rule, fills and
balance like any pot. Income categories and pots inside a covering parent's
subcategories SHALL NOT be buffers. Unmarking a buffer SHALL keep its rule,
fills and balance.

#### Scenario: The household's emergency budget
- **WHEN** the user marks "Emergency budget", which saves 500.00 a month up
  to 10,000.00, as a buffer
- **THEN** it is a buffer with a goal of 10,000.00 and still proposes 500.00
  a month until it holds 10,000.00

#### Scenario: A pot without a maximum
- **WHEN** the user tries to mark "Gifts", which has no rule, as a buffer
- **THEN** the system rejects it, saying a buffer saves up to a goal

#### Scenario: Switching a buffer's rule
- **WHEN** the user tries to switch the buffer "Emergency budget" to Add each
  month, or to remove its rule
- **THEN** the system rejects it, saying to unmark it as a buffer first

#### Scenario: Unmarking
- **WHEN** the user unmarks "Emergency budget" as a buffer
- **THEN** it keeps its rule, fills and balance

#### Scenario: Income can't be a buffer
- **WHEN** the user tries to mark "Salary", an Income category, as a buffer
- **THEN** the system rejects it

### Requirement: Buffer money
Buffer money at a date SHALL be the budget money minus what the non-buffer
pots hold above zero and minus the money waiting for a category: To assign
plus what the buffers hold. Planned money SHALL be what the non-buffer pots
hold above zero. A pot below zero SHALL lower buffer money.

#### Scenario: Buffers count as buffer money
- **WHEN** the budget money is 22,000.00, non-buffer pots hold 6,000.00,
  "Emergency budget" holds 14,000.00, nothing waits, and To assign is
  2,000.00
- **THEN** buffer money is 16,000.00 and planned money 6,000.00

#### Scenario: A pot below zero
- **WHEN** in the same month "Medical" goes to -120.00
- **THEN** buffer money is 15,880.00

#### Scenario: Paying out of a pot
- **WHEN** "Electricity" pays 1,200.00 out of the 1,200.00 it held
- **THEN** budget money and planned money both fall 1,200.00 and buffer
  money doesn't change

## REMOVED Requirements

### Requirement: A reserve's linked accounts
**Reason**: Linked off-budget accounts moved a buffer's total out of sight
and gave it a second figure next to its rule's maximum. The household that
asked for buffers keeps its bond outside the buffer.
**Migration**: Links are dropped. A buffer's total is its pot balance, and
its goal is its rule's maximum. Reserves whose rule has no maximum are
unmarked.

### Requirement: Reserve pots
**Reason**: Replaced by buffers: a buffer's goal is its rule's maximum, there are no linked accounts, and the names say what the money is for.
**Migration**: See "Buffer pots".

### Requirement: Free money
**Reason**: Free money called the buffer free, while the household sees it as money not to spend. It is now buffer money, and earmarked money is planned money; the figures are the same.
**Migration**: See "Buffer money".
