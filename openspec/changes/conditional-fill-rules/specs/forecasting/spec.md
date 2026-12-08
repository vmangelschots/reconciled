# Spec Delta

## ADDED Requirements

### Requirement: A reduced pot in the forecast
For a later month, the forecast SHALL spread a conditioned pot's reduced
amount when its reserve is below its goal today, and its full amount
otherwise. The current month SHALL spread Available as before.

#### Scenario: Buffer is below its goal
- **WHEN** it is 12 November, Buffer is below its goal and "Spending money"
  tops up to 400.00 at 50%
- **THEN** the forecast takes 200.00 spread over December

#### Scenario: Buffer is full
- **WHEN** Buffer is at its goal today
- **THEN** the forecast takes 400.00 spread over December
