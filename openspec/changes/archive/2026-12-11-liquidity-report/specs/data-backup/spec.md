# Spec Delta

## ADDED Requirements

### Requirement: Reserves and saving survive a backup
A backup SHALL hold which pots are reserves with their goals and linked
accounts, and which categories count as saving. A backup made before
reserves SHALL restore with no reserves and no category counting as saving.

#### Scenario: The buffer survives
- **WHEN** "Buffer" is a reserve with a 20,000.00 goal linked to "Bond
  2027", "Pension" counts as saving, and a backup is restored
- **THEN** "Buffer" is still a reserve with the same goal, linked to the
  restored "Bond 2027", and "Pension" still counts as saving

#### Scenario: A backup from before reserves
- **WHEN** a backup made before reserves is restored
- **THEN** it restores with no reserves and no category counting as saving
