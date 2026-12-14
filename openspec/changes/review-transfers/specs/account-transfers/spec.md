# Spec Delta

## MODIFIED Requirements

### Requirement: Mark a transaction as a transfer
The category picker in the ledger, in the add/edit transaction form and on
the Review page (see the `auto-categorization` capability)
SHALL offer the user's other active accounts as transfer targets, listed
after the categories. Choosing one SHALL make the transaction a transfer
to (for an outflow) or from (for an inflow) that account. A transfer between
two budget accounts (see the `envelopes` capability) SHALL have no category.
A loan account with a loan setup SHALL NOT be offered as a transfer target
in its paying account, and marking such a transfer SHALL be rejected,
because the schedule already posts the principal.

#### Scenario: Mark an outflow as a transfer
- **WHEN** the user opens the category picker on a -500.00 transaction in
  "Checking" and chooses "Savings"
- **THEN** the transaction becomes a transfer to "Savings" and its
  category is cleared

#### Scenario: The current and archived accounts are not offered
- **WHEN** the user opens the category picker on a transaction in
  "Checking"
- **THEN** "Checking" itself and archived accounts are not listed as
  transfer targets

#### Scenario: Transfers can be found by typing
- **WHEN** the user types "sav" in the picker
- **THEN** the "Savings" transfer option is listed among the matches

#### Scenario: A scheduled loan is not a transfer target from its payer
- **WHEN** "Mortgage" has a loan setup paid from "Crelan", and the user
  opens the category picker on a transaction in "Crelan"
- **THEN** "Mortgage" is not listed as a transfer target, and marking a
  "Crelan" transaction as a transfer to "Mortgage" through the API is
  rejected

#### Scenario: Marked from the Review page
- **WHEN** the user picks "Savings" under "Transfer to" for a -500.00
  "Checking" row on the Review page
- **THEN** the transaction becomes a transfer to "Savings", linked or with
  a created counterpart exactly as when marked in the ledger

### Requirement: An external transfer can have a category
A transfer between a budget account and an investment, property or loan
account SHALL be an external transfer. Its budget-account side SHALL accept
a category and keep the link. With a category, it SHALL spend from or bring
money into that category's pot. Without one, it SHALL change To assign. The
other side SHALL NOT take a category. Marking a transaction as an external
transfer SHALL keep a confirmed category but clear an unconfirmed guess.

#### Scenario: Investing every month
- **WHEN** a -200.00 transfer from "Crelan" to "Funds" is given the category
  "Investing", which has a pot
- **THEN** it stays linked to its "Funds" side, and "Investing"'s Spent
  includes 200.00

#### Scenario: The ledger shows both
- **WHEN** that transfer is shown in "Crelan"'s ledger
- **THEN** it reads "→ Funds" with the category "Investing"

#### Scenario: Not on the investment side
- **WHEN** the user tries to give the "Funds" side a category
- **THEN** the system rejects it

#### Scenario: A bond matures
- **WHEN** 10,000.00 comes back from "Bond" into "Spaarrekening" as a
  transfer without a category
- **THEN** To assign is 10,000.00 higher

#### Scenario: A guess does not survive becoming a transfer
- **WHEN** a -200.00 in "Crelan" has an unconfirmed guess "Groceries", and
  the user marks it as a transfer to "Funds"
- **THEN** it is linked to its "Funds" side without a category, and it is
  no longer waiting in Review

#### Scenario: A confirmed category is kept
- **WHEN** a -200.00 in "Crelan" has the confirmed category "Investing",
  and the user marks it as a transfer to "Funds"
- **THEN** it is linked to its "Funds" side and keeps "Investing"
