# Spec Delta

## ADDED Requirements

### Requirement: Conditions in a month's budget
The month's budget tool SHALL return each pot's condition, with its reserve,
percentage and whether it holds in that month. A proposal SHALL be the
reduced one when it holds.

#### Scenario: Halved through MCP
- **WHEN** a client asks for this month's budget while "Spending money" is
  halved
- **THEN** its condition says Buffer, 50% and holding, and its proposal is
  the reduced one
