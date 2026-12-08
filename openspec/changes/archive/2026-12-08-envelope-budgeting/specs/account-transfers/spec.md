# Spec Delta

## MODIFIED Requirements

### Requirement: Mark a transaction as a transfer
The category picker in the ledger and in the add/edit transaction form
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

### Requirement: Unlink a transfer
Choosing a category, or the "no category" option, for a transfer between
two budget accounts SHALL unlink it, as SHALL choosing a different account
(which then links to that account instead). After unlinking, the other side
SHALL become a normal uncategorized transaction, unless it was created by
the transfer and never confirmed by an import, in which case it SHALL be
deleted. An external transfer SHALL keep its link when its budget side gets
or loses a category (see "An external transfer can have a category").

#### Scenario: Picking a category unlinks
- **WHEN** the user picks "Groceries" for a transfer from "Checking" to
  "Savings" whose counterpart was imported from the bank
- **THEN** the transaction gets "Groceries", and the counterpart stays as
  an uncategorized transaction with no link

#### Scenario: An unconfirmed created counterpart is removed
- **WHEN** the user unlinks a transfer whose counterpart the app created
  and no import has confirmed
- **THEN** the created counterpart is deleted

## ADDED Requirements

### Requirement: An external transfer can have a category
A transfer between a budget account and an investment, property or loan
account SHALL be an external transfer. Its budget-account side SHALL accept
a category and keep the link. With a category, it SHALL spend from or bring
money into that category's pot. Without one, it SHALL change To assign. The
other side SHALL NOT take a category.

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
