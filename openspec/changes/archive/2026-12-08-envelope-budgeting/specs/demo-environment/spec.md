# Spec Delta

## MODIFIED Requirements

### Requirement: Demo data can be seeded on demand

The backend SHALL provide a command that creates a demo household with a login,
two current accounts, a savings account, transactions, bills and a loan, and
envelopes started three months before the month it runs in: a Top up to pot,
an Add each month pot, a Yearly pot, a By date pot, a Save up to pot and pots
without a rule, filled in each started month, with one pot below zero, an
Income category for the salary and a parent that groups its subcategories. The dates it creates SHALL be
relative to the day the command runs, and running it again SHALL NOT duplicate
the household. The command SHALL report the login it created.

#### Scenario: Seeding an empty installation
- **WHEN** the command runs against an installation with no households
- **THEN** a demo household exists with current-month bills, transactions and
  filled pots, and the reported login can sign in

#### Scenario: Seeding twice changes nothing
- **WHEN** the command runs a second time against an already seeded installation
- **THEN** no duplicate household, accounts, transactions or fills are created
