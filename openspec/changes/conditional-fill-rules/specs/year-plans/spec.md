# Spec Delta

## ADDED Requirements

### Requirement: Plans count the full amount
A year plan SHALL count a conditioned rule at its full amount, whether its
condition holds or not, and its row SHALL mention the condition, such as
"50% while Buffer is below goal".

#### Scenario: Spending money in the 2027 plan
- **WHEN** "Spending money" tops up to 400.00 at 50% while Buffer is below
  its goal, and Buffer is below it
- **THEN** the 2027 plan counts 4,800.00 for it and its row mentions the
  condition
