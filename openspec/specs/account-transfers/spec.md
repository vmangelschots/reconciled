# Account Transfers Specification

## Purpose

Lets the user record money moving between two of their own accounts as a
linked pair of transactions, so it counts toward both balances but never
as spending or income.

## Requirements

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

### Requirement: Link to a matching transaction
When a transaction is marked as a transfer, the system SHALL look in the
target account for an unlinked transaction with the opposite amount,
dated no more than 5 days before or after it. If there is one, the system
SHALL link the two. If there are several, it SHALL pick the one with the
closest date. Each side SHALL keep its own date. The matched transaction
SHALL lose its category. A split transaction and the parts of one SHALL
never be picked as the match.

#### Scenario: Link across different booking dates
- **WHEN** -500.00 on 3 March in "Checking" is marked as a transfer to
  "Savings", which has an unlinked +500.00 on 5 March
- **THEN** the two are linked, dated 3 and 5 March respectively

#### Scenario: Closest date wins
- **WHEN** "Savings" has unlinked +500.00 transactions on 1 March and 4
  March, and -500.00 on 3 March in "Checking" is marked as a transfer to
  "Savings"
- **THEN** it is linked to the 4 March transaction

#### Scenario: Too far apart does not match
- **WHEN** the only +500.00 in "Savings" is dated 9 March, and -500.00 on
  3 March is marked as a transfer to "Savings"
- **THEN** it is not linked to the 9 March transaction

#### Scenario: Splits are never matched
- **WHEN** the only +500.00 in "Savings" within the window is a split
  transaction, and -500.00 in "Checking" is marked as a transfer to
  "Savings"
- **THEN** it is not linked to the split transaction, and a counterpart
  is created in "Savings" instead

### Requirement: Create the counterpart when nothing matches
If no transaction in the target account matches, the system SHALL create
the opposite transaction there, on the same date, linked to the original.
The created transaction SHALL be marked as created by a transfer until an
import confirms it.

#### Scenario: Counterpart is created
- **WHEN** -500.00 on 3 March in "Checking" is marked as a transfer to
  "Savings", and "Savings" has no matching transaction
- **THEN** "Savings" gets a linked +500.00 transaction on 3 March, and
  both account balances reflect the transfer

### Requirement: Show transfers in the ledger
The ledger SHALL show a transfer in place of its category as "→ <account>"
for an outflow or "← <account>" for an inflow, naming the other account.

#### Scenario: Both sides show their direction
- **WHEN** -500.00 in "Checking" is linked to +500.00 in "Savings"
- **THEN** the Checking ledger shows "→ Savings" and the Savings ledger
  shows "← Checking"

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

### Requirement: Deleting one side of a transfer
Deleting a transaction that is part of a transfer SHALL unlink its
counterpart, which SHALL become a normal uncategorized transaction, or be
deleted too if it was created by the transfer and never confirmed by an
import.

#### Scenario: Delete one side
- **WHEN** the user deletes the -500.00 in "Checking" linked to an
  imported +500.00 in "Savings"
- **THEN** the +500.00 remains in "Savings", unlinked and uncategorized

### Requirement: Edits reach a created counterpart
Changing the amount or date of a transfer SHALL apply the same change
(with the opposite amount) to its counterpart if that counterpart was
created by the transfer and not yet confirmed by an import. Two linked
transactions that both came from the bank or were entered manually SHALL
be edited independently.

#### Scenario: Amount change follows to a created counterpart
- **WHEN** a transfer of -500.00 with a created counterpart is edited to
  -550.00
- **THEN** the counterpart becomes +550.00

#### Scenario: Confirmed sides are independent
- **WHEN** the date of one side of a transfer is changed, and both sides
  came from bank imports
- **THEN** the other side's date is unchanged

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
