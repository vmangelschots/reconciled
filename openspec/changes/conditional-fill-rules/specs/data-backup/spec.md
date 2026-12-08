# Spec Delta

## ADDED Requirements

### Requirement: Conditions survive a backup
A backup SHALL hold each rule's condition with its reserve and percentage. A
backup made before conditions SHALL restore without any.

#### Scenario: The halving rule survives
- **WHEN** "Spending money" is halved while Buffer is below its goal and a
  backup is restored
- **THEN** "Spending money" still has the condition on the restored Buffer
  at 50%

#### Scenario: A backup from before conditions
- **WHEN** a backup made before conditions is restored
- **THEN** it restores with no conditions
