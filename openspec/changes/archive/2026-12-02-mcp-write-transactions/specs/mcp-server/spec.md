# Spec Delta

## REMOVED Requirements

### Requirement: Nothing can be changed through the endpoint
**Reason**: Tokens with write access can now add, categorize and split
transactions. What is still guaranteed moves to "Read-only tokens can't
change anything", "Only these tools change anything" and "Due installments
are booked before a tool runs".
**Migration**: Existing tokens stay read-only and keep today's behavior. To
let an assistant write, create a new token with "Read & write" access.

## MODIFIED Requirements

### Requirement: One household per request
Every tool SHALL read and change only the household of the token used.
Nothing from any other household SHALL be returned or changed, including
through ids of transactions, accounts and categories.

#### Scenario: An id from another household
- **WHEN** a client using a token for one household asks for a transaction
  by an id that belongs to another household
- **THEN** the tool answers that the transaction doesn't exist, as for an id
  that never existed

#### Scenario: Categorizing with another household's category
- **WHEN** a client with a read & write token categorizes one of its own
  transactions with a category id that belongs to another household
- **THEN** the call returns an error that the category doesn't exist, and
  nothing is changed in either household

### Requirement: Clear errors
A tool call with invalid arguments, an unknown tool or an id that doesn't
exist SHALL return an error result with a short message saying what was
wrong, so the assistant can correct its call. Nothing SHALL be read for a
call with invalid arguments, and a write tool call that returns an error
SHALL change nothing.

#### Scenario: A bad month
- **WHEN** a client asks for the budget of month "2026-13"
- **THEN** the call returns an error saying the month must be a valid
  "YYYY-MM"

#### Scenario: An unknown tool
- **WHEN** a client calls a tool that doesn't exist
- **THEN** the server answers that the tool is unknown

#### Scenario: A rejected write changes nothing
- **WHEN** a client categorizes three transactions and the third id doesn't
  exist
- **THEN** the call returns an error naming that id, and none of the three
  transactions is changed

## ADDED Requirements

### Requirement: Read-only tokens can't change anything
A token with read-only access SHALL see only the tools that read when it
lists the tools, and every tool it sees SHALL be marked read-only. If it
calls a tool that changes something, the call SHALL return an error saying
the token can only read, and nothing SHALL be changed.

#### Scenario: Listing tools with a read-only token
- **WHEN** a client with a read-only token lists the tools
- **THEN** only reading tools are listed, each marked read-only

#### Scenario: Calling a write tool with a read-only token
- **WHEN** a client with a read-only token calls add_transaction
- **THEN** the call returns an error saying this token can only read and a
  read & write token is needed, and no transaction is added

### Requirement: Only these tools change anything
A token with read & write access SHALL see the reading tools plus the tools
to add a transaction, categorize transactions, split a transaction and
unsplit one, and nothing else that changes data. The tools that change data
SHALL NOT be marked read-only, and SHALL NOT edit, delete, or create
anything other than what they describe.

#### Scenario: Listing tools with a read & write token
- **WHEN** a client with a read & write token lists the tools
- **THEN** the reading tools and the four write tools are listed, and only
  the write tools are not marked read-only

### Requirement: Due installments are booked before a tool runs
The app's own catch-up of due loan installments SHALL run before any tool
reads or changes anything, the same as when a page loads, so tools and pages
agree.

#### Scenario: An installment fell due
- **WHEN** a loan installment fell due today and nobody has opened the app
  since, and a client asks for the account balances
- **THEN** the installment is booked as it would be on a page load, and the
  balances match what the Accounts page will show

### Requirement: Writes follow the app's rules
Each write SHALL follow the same rules as doing it in the app: the
transactions, transaction-splits and account-transfers rules. Value
adjustments, transactions of covered entries and archived accounts SHALL be
refused where the app refuses them. A tab group SHALL NOT be used as a
category. Each call SHALL succeed or fail as a whole.

#### Scenario: Splitting a transfer
- **WHEN** a client splits a transaction that is a transfer to "Savings"
- **THEN** the call returns an error saying a transfer can't be split, and
  the transfer stays linked

#### Scenario: Categorizing a value adjustment
- **WHEN** a client categorizes a value adjustment
- **THEN** the call returns an error saying a value adjustment can't be
  categorized, and it is unchanged

### Requirement: Confirmed or unconfirmed categories
A write tool that sets a category SHALL take an optional `confirmed` flag,
false when not given. A confirmed category SHALL count as one the user
assigned. An unconfirmed one SHALL be recorded as an AI guess (see
auto-categorization), with the optional short `reason` the assistant gives,
and SHALL appear on the Review page until the user confirms or corrects it.

#### Scenario: An unconfirmed category
- **WHEN** a client categorizes a "Pizzeria" transaction as "Restaurants"
  with reason "Payee is a restaurant" and no confirmed flag
- **THEN** the transaction's category is an unconfirmed "Restaurants"
  marked as an AI guess, and the Review page lists it with that reason

#### Scenario: A confirmed category
- **WHEN** a client categorizes a transaction as "Groceries" with confirmed
  true
- **THEN** the transaction's category is a confirmed "Groceries", it isn't
  listed on the Review page, and it counts as history for future guesses

### Requirement: Add a transaction
A tool SHALL add a transaction to an open account with a date, a non-zero
amount, a payee, optional notes, and optionally a category or a transfer
account, not both. It SHALL return the new transaction as one-transaction
reading returns it. A transfer account SHALL be linked as account-transfers
describes.

#### Scenario: Adding a cash expense
- **WHEN** a client adds "-12.40" on 2026-12-01 to "Wallet" with payee
  "Bakery" and category "Groceries"
- **THEN** the transaction is added to "Wallet", the balance drops by
  12.40, and the new transaction is returned with its id

#### Scenario: Adding to an archived account
- **WHEN** a client adds a transaction to an archived account
- **THEN** the call returns an error saying archived accounts can't get new
  transactions, and nothing is added

#### Scenario: A zero amount
- **WHEN** a client adds a transaction with amount "0"
- **THEN** the call returns an error saying the amount must not be zero

#### Scenario: Adding a transfer
- **WHEN** a client adds "-200.00" to "Checking" with transfer account
  "Savings" and no matching transaction exists in "Savings"
- **THEN** the transaction is added as a transfer, and a +200.00
  transaction is created in "Savings", linked to it

### Requirement: Categorize transactions
A tool SHALL give up to 100 transactions or split parts, by id, the same
category, or make each a transfer to the same account. Exactly one of a
category and a transfer account SHALL be given. Setting a category on a
transfer SHALL unlink it as the app does. A split transaction itself SHALL
be refused; its parts can be categorized.

#### Scenario: Categorizing several transactions
- **WHEN** a client categorizes three uncategorized transactions as
  "Transport"
- **THEN** all three have the category "Transport" and the tool returns
  them

#### Scenario: Categorizing a part
- **WHEN** a client categorizes one part of a split as "Household"
- **THEN** that part's category is "Household" and the other parts are
  unchanged

#### Scenario: Categorizing a split transaction
- **WHEN** a client categorizes a transaction that is split
- **THEN** the call returns an error saying to categorize its parts or
  unsplit it, and nothing is changed

#### Scenario: Making a transaction a transfer
- **WHEN** a client categorizes a -500.00 "Checking" transaction with
  transfer account "Savings", and "Savings" has a +500.00 transaction two
  days later
- **THEN** the two transactions are linked as a transfer, as the ledger
  would link them

#### Scenario: Too many at once
- **WHEN** a client categorizes 101 transactions in one call
- **THEN** the call returns an error saying at most 100 can be categorized
  at once

### Requirement: Split a transaction
A tool SHALL split a transaction into parts, or replace an existing split's
parts, given each part's amount and optionally a category or a transfer
account, and notes. The parts SHALL follow the transaction-splits rules.
The tool SHALL return the transaction with its parts.

#### Scenario: Splitting a supermarket receipt
- **WHEN** a client splits a -85.00 "Supermarket" transaction into -60.00
  "Groceries" and -25.00 "Household"
- **THEN** the transaction is split into those two parts and returned with
  them

#### Scenario: Parts that don't add up
- **WHEN** a client splits a -85.00 transaction into -60.00 and -20.00
- **THEN** the call returns an error saying the parts must add up to the
  transaction's amount, and the transaction is unchanged

#### Scenario: Changing an existing split
- **WHEN** a client splits a transaction that is already split into
  "Groceries" and "Household", giving -50.00 "Groceries" and -35.00
  "Household"
- **THEN** the split's parts are replaced by those two

### Requirement: Unsplit a transaction
A tool SHALL unsplit a split transaction, keeping an optional category or
transfer account, as the transaction-splits capability describes. A kept
category SHALL follow the confirmed flag.

#### Scenario: Unsplit to a category
- **WHEN** a client unsplits a transaction and keeps "Restaurants" with
  confirmed true
- **THEN** it has no parts and its category is a confirmed "Restaurants"

#### Scenario: Unsplitting a transaction that isn't split
- **WHEN** a client unsplits a transaction that has no parts
- **THEN** the call returns an error saying it isn't split
