# Transactions Specification

## Purpose

The transaction ledger records the flow of money through an account over
time - the record that account balances, budgets, and forecasts are all
computed from.

## Requirements

### Requirement: Create manual transaction
The system SHALL allow the user to manually add a transaction to an
account with a date, an amount (positive for inflow, negative for
outflow), a payee or description, and an optional category.

#### Scenario: Add an expense transaction
- **WHEN** the user adds a transaction to "Main Checking" dated today for
  -42.50 with payee "Grocery Store"
- **THEN** the transaction is created on that account and the account's
  current balance decreases by 42.50

#### Scenario: Amount is required and non-zero
- **WHEN** the user submits a transaction with no amount or an amount of
  zero
- **THEN** the system rejects the request

### Requirement: Edit transaction
The system SHALL allow the user to edit a transaction's date, amount,
payee, category, and notes after it has been created.

#### Scenario: Correct a mistyped amount
- **WHEN** the user edits a transaction's amount from -42.50 to -45.00
- **THEN** the transaction is updated and the account's current balance
  reflects the corrected amount

### Requirement: Delete transaction
The system SHALL allow the user to delete a transaction.

#### Scenario: Delete a transaction
- **WHEN** the user deletes a transaction of -42.50 from an account
- **THEN** the transaction no longer appears in the ledger and the
  account's current balance increases by 42.50

### Requirement: Categorize transaction
The system SHALL allow each transaction to be assigned to at most one
budget category (top-level or subcategory), or left uncategorized. A
category the user assigns, from the inline control or the add or edit
form, SHALL be confirmed (see the `auto-categorization` capability).

#### Scenario: Assign a category
- **WHEN** the user assigns the category "Groceries" to a transaction
- **THEN** the transaction's amount counts toward the "Groceries" category
  for its transaction month

#### Scenario: Leave a transaction uncategorized
- **WHEN** a transaction has no category assigned
- **THEN** the system still lists it in the ledger but does not count it
  toward any category's spend

#### Scenario: Saving the edit form confirms the category
- **WHEN** the user opens the edit form of a transaction with an
  unconfirmed "Groceries", changes only its notes and saves
- **THEN** the transaction's category is a confirmed "Groceries"

### Requirement: Inline category editing in the ledger
In the transaction ledger, the system SHALL let the user change a
transaction's category directly from its row via a searchable control
that filters existing categories as the user types, without opening a
separate edit form.

#### Scenario: Change a transaction's category inline
- **WHEN** the user clicks a transaction's category cell in the ledger
  and selects a different existing category from the filtered list
- **THEN** the transaction is reassigned to that category immediately,
  without the user opening the row's full edit form

#### Scenario: Filter narrows as the user types
- **WHEN** the user opens the inline category control and types part of
  a category's name
- **THEN** only categories (and subcategories, shown with their parent
  for context) whose name matches what was typed remain selectable

### Requirement: Create category from the inline control
If no existing category matches what the user typed in the ledger's
inline category control, the system SHALL offer to create a new
top-level category with that name and assign it to the transaction in
the same action.

#### Scenario: Create a new category from the inline control
- **WHEN** the user types a name with no matching existing category into
  the inline control and confirms the offered "Create" option
- **THEN** a new top-level category with that name is created and
  immediately assigned to the transaction

### Requirement: List and filter transactions
The system SHALL allow the user to list an account's transactions and
filter them by date range, category, and a text search over payee and
notes.

#### Scenario: Filter by date range and category
- **WHEN** the user filters an account's transactions to the current
  month and category "Groceries"
- **THEN** the system returns only that account's transactions in the
  current month assigned to "Groceries"

### Requirement: Transaction form uses the searchable category picker
The add and edit transaction forms SHALL use the searchable category
picker (see the `category-picker` capability) for the category field. Its
"no category" option is "Uncategorized", and subcategories are shown with
their parent. The forms SHALL NOT offer to create a category.

#### Scenario: Pick a category in the add form by typing
- **WHEN** the user tabs to the add form's category field, types "groc"
  and presses Tab
- **THEN** "Groceries" is set as the form's category and focus moves to
  the next field in the form

#### Scenario: Pick a subcategory in the edit form
- **WHEN** the user edits a transaction, types "super" in the category
  field, presses Enter and saves
- **THEN** the transaction is saved with the "Groceries / Supermarket"
  subcategory

### Requirement: Ledger category filter uses the searchable category picker
The ledger's category filter SHALL use the searchable category picker,
with "All" as its "no category" option (no category filter applied).
Subcategories are shown with their parent. The filter SHALL NOT offer to
create a category.

#### Scenario: Filter by typing a category name
- **WHEN** the user focuses the ledger's category filter, types "trans"
  and presses Enter
- **THEN** the ledger lists only transactions in "Transport"

#### Scenario: Clear the filter from the keyboard
- **WHEN** a category filter is applied and the user opens the filter,
  types "all" and presses Enter
- **THEN** the filter is cleared and transactions from all categories are
  listed

### Requirement: Inline category changes show immediately
When the user picks or creates a category from a ledger row's inline
control, the row SHALL show the new category at once, before the server
confirms it, and the ledger SHALL NOT reload to show it. If the server
rejects the change, the row SHALL return to its previous category and the
user SHALL see an error.

#### Scenario: Row updates before the save completes
- **WHEN** the user picks "Groceries" for a row and the save request is
  still in flight
- **THEN** the row already shows "Groceries", and no ledger reload is
  requested

#### Scenario: A failed save reverts the row
- **WHEN** the user picks "Groceries" for a row whose category was
  "Transport" and the save request fails
- **THEN** the row shows "Transport" again and an error message is shown

#### Scenario: A created category shows before it exists on the server
- **WHEN** the user creates "Pets" from a row's inline control
- **THEN** the row shows "Pets" immediately, and keeps showing it once
  the category and the reassignment are saved

### Requirement: Ledger shows transaction notes
The transaction ledger SHALL show each transaction's notes in its own
column. A note too long for the column SHALL stay on one line, cut off,
with its full text available on hover. A transaction without notes SHALL
show an empty cell.

#### Scenario: Notes are visible in the ledger
- **WHEN** a transaction has the note "Split with my sister"
- **THEN** its ledger row shows "Split with my sister" in the Notes column

#### Scenario: Long notes are cut off with the full text on hover
- **WHEN** a transaction's note is longer than the Notes column
- **THEN** the row stays one line high, the note is cut off, and hovering
  over it shows the whole note

#### Scenario: No notes
- **WHEN** a transaction has no notes
- **THEN** its Notes cell is empty and shows no hover text

### Requirement: Each account's ledger has its own address
Each account's transactions SHALL open at an address of their own. The
plain Transactions address SHALL open the account last opened in this
browser, or the first active account when there is none or it is gone.
The ledger SHALL NOT offer an account dropdown.

#### Scenario: Open an account directly
- **WHEN** the user opens Crelan's ledger address
- **THEN** Crelan's transactions are shown

#### Scenario: Back to the last account
- **WHEN** the user last opened Crelan and later selects Transactions in
  the tab bar
- **THEN** Crelan's transactions open

#### Scenario: Nothing opened yet
- **WHEN** no account was opened before in this browser
- **THEN** Transactions opens the first active account

### Requirement: Archived and unknown accounts in the ledger
An archived account's ledger address SHALL still open, marked
"Archived", without the form to add transactions. An address for an
account that doesn't exist SHALL go to the plain Transactions address
with a notice.

#### Scenario: An archived account
- **WHEN** the user opens the ledger address of the archived "Old"
  account, for example through a transfer link
- **THEN** its transactions are shown, marked "Archived", with no add
  form

#### Scenario: An unknown account
- **WHEN** the user opens a ledger address for an account that doesn't
  exist
- **THEN** the last-opened account's transactions open and a notice says
  the account wasn't found

### Requirement: An empty ledger points to Import
A ledger with no transactions SHALL offer Import, opening the Import
page with that account selected.

#### Scenario: A new account
- **WHEN** the user opens the ledger of "Savings", which has no
  transactions
- **THEN** the ledger offers Import, which opens Import on "Savings"

### Requirement: Opening a ledger on a date range
A link to an account's ledger or to All accounts SHALL be able to set its
date filters, its category filter and whether that filter includes
subcategories in the address, so the ledger opens filtered that way. The
user SHALL be able to change or clear them as usual.

#### Scenario: Opened on a month
- **WHEN** the user opens an account's ledger with September 2026 as its
  date range in the address
- **THEN** the ledger lists September 2026, with both date filters filled
  in

#### Scenario: Opened on a category
- **WHEN** the user opens All accounts with "Food", its subcategories and
  December 2026 in the address
- **THEN** the category filter shows "Food" with Include subcategories on,
  and the dates are 1-31 December 2026

#### Scenario: Malformed dates
- **WHEN** a date in the address is malformed
- **THEN** that filter stays empty

#### Scenario: An unknown category
- **WHEN** the category in the address doesn't exist
- **THEN** the category filter stays on "All"

### Requirement: All accounts ledger
Transactions SHALL offer an All accounts ledger at an address of its own,
titled "All accounts". It SHALL list the transactions of every account,
archived ones included, newest first, with each row's account linking to
that account's ledger. Rows on a tab SHALL stay on the tab's page, as in an
account's ledger.

#### Scenario: Spending from two accounts
- **WHEN** "Groceries" has 3 transactions on Crelan and 2 on Revolut in
  December and the user opens All accounts filtered to "Groceries" and
  December
- **THEN** the 5 transactions are listed newest first, each with its
  account

#### Scenario: Nothing to show
- **WHEN** no transaction matches the filters
- **THEN** the ledger says there are no transactions for these filters, and
  does not offer Import

#### Scenario: Going to an account
- **WHEN** the user selects a row's account name
- **THEN** that account's ledger opens

### Requirement: What the All accounts ledger offers
The All accounts ledger SHALL offer the same filters, inline category
editing, notes, splits and row actions as an account's ledger. It SHALL NOT
offer a form to add a transaction, Import, Set value, the loan schedule or
a balance.

#### Scenario: No add form
- **WHEN** the user opens All accounts
- **THEN** there is no form to add a transaction and no account actions

#### Scenario: Fixing a category there
- **WHEN** in All accounts the user changes a Revolut transaction's
  category from "Groceries" to "Household"
- **THEN** the row shows "Household" straight away, as in an account's
  ledger

### Requirement: Including subcategories in the category filter
When the category filter is set to a category that has subcategories, the
ledger SHALL offer "Include subcategories". With it on, the ledger SHALL
list transactions in the category and in any of its subcategories; with it
off, only those in the category itself. Choosing a parent in the filter
SHALL turn it on.

#### Scenario: A parent with its subcategories
- **WHEN** the user filters on "Food" with Include subcategories on
- **THEN** transactions in "Food", "Restaurants" and "Snacks" are listed,
  and a split transaction is listed when any of its parts is in one of them

#### Scenario: The parent alone
- **WHEN** the user turns Include subcategories off
- **THEN** only transactions in "Food" itself are listed

#### Scenario: A category without subcategories
- **WHEN** the filter is set to "Groceries", which has no subcategories
- **THEN** Include subcategories is not shown
