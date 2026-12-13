# Spec Delta

## ADDED Requirements

### Requirement: Buffers and buffer money in a month's budget
The month's budget tool SHALL also return buffer money and planned money, and
for each buffer its goal, balance and how far it is below its goal, with the
same figures as the Budgets page.

#### Scenario: The emergency budget through MCP
- **WHEN** a client asks for this month's budget and "Emergency budget" is
  3,200.00 below its 10,000.00 goal
- **THEN** the result marks "Emergency budget" a buffer with balance
  6,800.00, goal 10,000.00 and 3,200.00 below, along with buffer money and
  planned money

### Requirement: Conditions in a month's budget
The month's budget tool SHALL return each pot's condition, with its buffer,
percentage, whether it holds in that month and, while it holds, the reduced
amount. The rule's amount SHALL stay the full one, and the proposal SHALL be
the reduced one when it holds.

#### Scenario: Halved through MCP
- **WHEN** a client asks for this month's budget while "Spending money", which
  tops up to 400.00, is halved
- **THEN** its condition says Emergency budget, 50%, holding and 200.00, its
  rule still says 400.00, and its proposal is the reduced one

## REMOVED Requirements

### Requirement: Reserves and free money in a month's budget
**Reason**: Reserves are buffers without linked accounts, and free and earmarked money are buffer and planned money.
**Migration**: See "Buffers and buffer money in a month's budget".
