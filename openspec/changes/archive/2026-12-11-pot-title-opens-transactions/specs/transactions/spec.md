## ADDED Requirements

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

## MODIFIED Requirements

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
