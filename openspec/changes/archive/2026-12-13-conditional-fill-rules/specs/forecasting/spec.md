# Spec Delta

## ADDED Requirements

### Requirement: A reduced pot in the forecast
For a later month, the forecast SHALL spread a conditioned pot's reduced
amount when its buffer is below its goal today, and its full amount
otherwise. The current month SHALL spread Available as before.

#### Scenario: The emergency budget is below its goal
- **WHEN** it is 12 November, Emergency budget is below its goal and
  "Spending money" tops up to 400.00 at 50%
- **THEN** the forecast takes 200.00 spread over December

#### Scenario: The emergency budget is full
- **WHEN** Emergency budget is at its goal today
- **THEN** the forecast takes 400.00 spread over December
