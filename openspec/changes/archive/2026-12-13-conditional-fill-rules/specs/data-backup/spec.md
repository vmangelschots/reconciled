# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Reserves and saving survive a backup`
- TO: `### Requirement: Buffers and saving survive a backup`

## MODIFIED Requirements

### Requirement: Buffers and saving survive a backup
A backup SHALL hold which pots are buffers and which categories count as
saving. A backup made before reserves SHALL restore with no buffers and no
category counting as saving. A backup from before buffers replaced reserves
SHALL restore its reserves as buffers when their rule has a maximum, and
without goals or linked accounts.

#### Scenario: The buffer survives
- **WHEN** "Emergency budget" is a buffer, "Pension" counts as saving, and a
  backup is restored
- **THEN** "Emergency budget" is still a buffer and "Pension" still counts as
  saving

#### Scenario: A backup from before reserves
- **WHEN** a backup made before reserves is restored
- **THEN** it restores with no buffers and no category counting as saving

#### Scenario: A backup with reserves and a linked bond
- **WHEN** a backup holds "Buffer", a reserve that saves up to 10,000.00 with
  a 20,000.00 goal linked to "Bond 2027", and "Gifts", a reserve without a
  rule
- **THEN** "Buffer" restores as a buffer with a goal of 10,000.00, "Bond
  2027" restores as an ordinary account, and "Gifts" restores as an ordinary
  pot

## ADDED Requirements

### Requirement: Conditions survive a backup
A backup SHALL hold each rule's condition with its buffer and percentage. A
backup made before conditions SHALL restore without any.

#### Scenario: The halving rule survives
- **WHEN** "Spending money" is halved while Emergency budget is below its
  goal and a backup is restored
- **THEN** "Spending money" still has the condition on the restored
  Emergency budget at 50%

#### Scenario: A backup from before conditions
- **WHEN** a backup made before conditions is restored
- **THEN** it restores with no conditions
