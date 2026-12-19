# Spec Delta

## MODIFIED Requirements

### Requirement: Demo data can be seeded on demand

The backend SHALL provide a command that creates a demo household with a login,
two current accounts, a savings account, a credit card, transactions, bills and
a loan, and envelopes started three months before the month it runs in: a Top up to pot,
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

## ADDED Requirements

### Requirement: Demo data looks like a real household

The demo household SHALL hold about four months of transactions, up to the day
the command runs, for a fictional family: income each month, bills paid around
their day, everyday spending whose amounts vary, and moves between the
household's own accounts. It SHALL show linked transfers, a split transaction,
a tab with money lent and repaid, loan installments matched to the loan's
schedule, and recent transactions waiting in Review.

#### Scenario: Months of history
- **WHEN** the demo household has been seeded
- **THEN** each of the four months before the current one has salary income,
  paid bills and grocery spending, and the current month has transactions up
  to today and none after it

#### Scenario: Spending varies
- **WHEN** the grocery transactions of the seeded months are listed
- **THEN** they come from several shops and their amounts are not all the same

#### Scenario: Features have something to show
- **WHEN** the demo household has been seeded
- **THEN** it has at least one transfer between two of its accounts, one split
  transaction, one tab with an open balance, a loan whose due installments are
  matched to payments, and at least one transaction waiting in Review

### Requirement: Demo data is fictional and repeatable

The demo data SHALL NOT contain real people, employers, addresses or account
numbers; only national chains and services may appear by name. Seeding on the
same day SHALL produce the same household, transaction for transaction.

#### Scenario: The same day gives the same data
- **WHEN** the demo household is reset twice on the same day
- **THEN** both runs produce the same accounts, categories, transactions,
  amounts and fills
