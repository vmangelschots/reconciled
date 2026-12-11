# Spec Delta

## ADDED Requirements

### Requirement: Reserves and free money in a month's budget
The month's budget tool SHALL also return free and earmarked money, and for
each reserve its goal, linked accounts, total and how far it is below its
goal, with the same figures as the Budgets page.

#### Scenario: The buffer through MCP
- **WHEN** a client asks for this month's budget and "Buffer" is 3,200.00
  below its 20,000.00 goal
- **THEN** the result marks "Buffer" a reserve with total 16,800.00, goal
  20,000.00 and 3,200.00 below, along with free and earmarked money
