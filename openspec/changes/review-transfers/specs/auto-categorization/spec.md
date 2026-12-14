# Spec Delta

## ADDED Requirements

### Requirement: Resolve a Review group or row as a transfer
The Review pickers SHALL offer the user's other accounts as transfer
targets after the categories, as the ledger does. Choosing one in a group's
picker SHALL mark all of its transactions as transfers with that account,
all or none. Choosing one on a row SHALL mark only that row. The resolved
group or row SHALL leave the page at once, and failure SHALL bring it back
with an error.

#### Scenario: A group of savings moves becomes transfers
- **WHEN** a "No category yet" group holds three -200.00 outflows to "KBC
  Spaarrekening" from "Checking", and the user picks "Savings" under
  "Transfer to" in the group's picker
- **THEN** all three become transfers to "Savings" and the group leaves
  the page

#### Scenario: One row of a group becomes a transfer
- **WHEN** the user expands a group of 4 guessed as "Groceries" and picks
  "Savings" under "Transfer to" for one of its rows
- **THEN** that transaction becomes a transfer to "Savings", and the group
  shows 3 transactions still guessed as "Groceries"

#### Scenario: Inflows offer "Transfer from"
- **WHEN** the user opens the picker of a group of inflows
- **THEN** the accounts are listed under "Transfer from"

#### Scenario: A failed group transfer changes nothing
- **WHEN** the user picks a transfer target for a group of 3 and one of
  the transfers is rejected
- **THEN** none of the three is a transfer, the group shows again with its
  guess, and an error message is shown

### Requirement: A Review group offers only targets valid for every row
A group's picker SHALL leave out every account that one of its transactions
is in, every archived account, and every loan account whose loan setup is
paid from one of those accounts. A row's picker SHALL offer that row's own
targets, as the ledger does for its account.

#### Scenario: A group across two accounts
- **WHEN** a group holds rows from "Checking" and "Joint", and the user
  also has "Savings"
- **THEN** the group's picker offers "Savings" but not "Checking" or
  "Joint", and a "Checking" row's picker offers "Joint" and "Savings"

#### Scenario: A scheduled loan is left out
- **WHEN** "Mortgage" has a loan setup paid from "Crelan", and a group
  holds a row from "Crelan"
- **THEN** the group's picker does not offer "Mortgage"

### Requirement: Review refreshes after a transfer
After transactions are marked as transfers from the Review page, the page
SHALL reload its groups and the navigation's review count, so a linked
counterpart that was waiting in Review, as a guess or without a category,
leaves the page too.

#### Scenario: The other side was waiting in Review
- **WHEN** "Savings" has an uncategorized +200.00 listed in Review, and the
  user marks the matching -200.00 in "Checking" as a transfer to "Savings"
- **THEN** the two are linked, and neither is listed on the Review page or
  counted in the Review entry
