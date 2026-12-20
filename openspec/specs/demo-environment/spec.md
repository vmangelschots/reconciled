# demo-environment Specification

## Purpose
A permanent, publicly reachable instance of the app filled with disposable demo
data, so the app can be shown and clicked through without exposing or risking a
real household.

## Requirements

### Requirement: The demo environment is separate from any real instance

The system SHALL run a demo instance at `https://reconciled-test.mangelschots.org`
with its own database, volume and credentials. It SHALL share no database,
Secret or storage with a production instance, and SHALL NOT hold real household
data.

#### Scenario: Demo data never reaches production
- **WHEN** a visitor adds an account or imports transactions on the demo hostname
- **THEN** no production instance sees that data, and the demo instance's own
  database is the only place it is stored

#### Scenario: Restarting keeps the demo data
- **WHEN** the demo instance's pods are deleted and recreated
- **THEN** the demo household and its transactions are still there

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

### Requirement: Demo data looks like a real household

The demo household SHALL hold about four months of transactions, up to the day
the command runs, for a fictional family: income each month, bills paid around
their day, everyday spending whose amounts vary, and moves between the
household's own accounts. It SHALL show linked transfers, a split transaction,
a tab with money lent and repaid, loan installments matched to the loan's
schedule, recent transactions waiting in Review, and expected income for its
salaries and child benefit.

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

#### Scenario: Income is expected in the forecast
- **WHEN** the demo household has been seeded
- **THEN** its salaries and child benefit are expected items, the forecast
  counts income as expected, and an item that already came this month is
  not expected again until next month

### Requirement: Demo data is fictional and repeatable

The demo data SHALL NOT contain real people, employers, addresses or account
numbers; only national chains and services may appear by name. Seeding on the
same day SHALL produce the same household, transaction for transaction.

#### Scenario: The same day gives the same data
- **WHEN** the demo household is reset twice on the same day
- **THEN** both runs produce the same accounts, categories, transactions,
  amounts and fills

### Requirement: Demo data resets daily

The demo environment SHALL replace its demo data once a day at a fixed time:
everything visitors entered SHALL be removed and the seeded household SHALL be
recreated with dates relative to that day. The app SHALL remain reachable
throughout, and the demo login SHALL work again after the reset.

#### Scenario: Visitor data disappears
- **WHEN** a visitor adds transactions, then the daily reset runs
- **THEN** those transactions are gone and the demo household matches a fresh
  seed for that day

#### Scenario: Login survives the reset
- **WHEN** the daily reset has finished
- **THEN** signing in with the documented demo credentials works

### Requirement: The demo environment has no real integrations

The demo environment SHALL run without Enable Banking credentials, without an
OpenAI key, without a single sign-on provider and without a scheduled bank sync,
and SHALL NOT call those services. Its login SHALL be documented publicly, and
the environment SHALL be described as disposable.

#### Scenario: Everything works without credentials
- **WHEN** the demo environment runs with no Enable Banking or OpenAI values
- **THEN** the seeded household can be viewed, budgets can be edited and files
  can be imported, with only history-based behaviour for categories

#### Scenario: No sync is scheduled
- **WHEN** the demo environment's jobs are listed
- **THEN** no bank-sync job exists, and the app does not claim a next sync time

#### Scenario: Password sign-in only
- **WHEN** someone opens the demo's sign-in page
- **THEN** it offers only the username and password form, and the documented
  demo credentials sign in
