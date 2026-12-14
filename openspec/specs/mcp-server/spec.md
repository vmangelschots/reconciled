# mcp-server Specification

## Purpose

Lets AI assistants and other MCP clients read a household's budget,
transactions and reports through a Model Context Protocol endpoint, with the
same figures the app's pages show. With a read & write token they can also
add, categorize and split transactions, under the same rules as the app.

## Requirements

### Requirement: An MCP endpoint
The app SHALL offer an MCP server at `/mcp` on its own host, using MCP's
Streamable HTTP transport. A client SHALL be able to initialize, list the
tools and call them, with each request answered on its own. The server SHALL
NOT open event streams and SHALL NOT keep sessions between requests.

#### Scenario: Connecting a client
- **WHEN** an MCP client configured with the endpoint URL and a valid token
  initializes
- **THEN** the server answers with its name, version and tool support, and
  the client can list and call the tools

#### Scenario: Asking for an event stream
- **WHEN** a client asks the endpoint for an event stream
- **THEN** the request is refused as not supported, and the client carries
  on with plain requests

### Requirement: Protocol version
The server SHALL answer an initialize request with the protocol version the
client asked for when the server supports it, and otherwise with the newest
version it supports.

#### Scenario: A supported version
- **WHEN** a client initializes asking for a protocol version the server
  supports
- **THEN** the server answers with that version

#### Scenario: An unknown version
- **WHEN** a client asks for a version the server doesn't know
- **THEN** the server answers with the newest version it supports

### Requirement: Requests need a token
Every request to the endpoint SHALL carry a valid personal access token as a
bearer token (see access-tokens). Without one, or with a revoked or unknown
token, the request SHALL be refused as unauthorized before anything is read,
and the answer SHALL say a bearer token is expected.

#### Scenario: No token
- **WHEN** a client calls the endpoint without an Authorization header
- **THEN** it is refused as unauthorized and nothing is read

#### Scenario: A signed-in browser session
- **WHEN** a request carries a signed-in session cookie but no token
- **THEN** it is refused as unauthorized

### Requirement: Foreign web pages can't use the endpoint
A request that comes from a web page on another site SHALL be refused, even
with a valid token. Requests from MCP clients that don't send an Origin, and
from the app's own origin, SHALL be accepted.

#### Scenario: A page on another site
- **WHEN** a request with a valid token carries an Origin header from a site
  other than the app's own
- **THEN** it is refused and nothing is read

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

### Requirement: Amounts, dates and months
Tools SHALL give amounts as decimal strings with the currency code, with a
minus for money going out (for example "-42.50 EUR"). Dates SHALL be ISO
dates ("2026-11-19") and months "YYYY-MM". Tools that take a month SHALL use
the current month when none is given.

#### Scenario: An expense
- **WHEN** a tool returns a transaction of 42.50 euro going out
- **THEN** its amount reads "-42.50 EUR"

#### Scenario: No month given
- **WHEN** a client asks for the budget without a month in November 2026
- **THEN** the tool returns November 2026's budget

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

### Requirement: Tools describe themselves
Each tool SHALL have a description and an input schema that tell an
assistant what it returns, which arguments it takes, and how the figures are
counted (for example that a parent's budget covers its subcategories). The
descriptions SHALL use the app's own terms.

#### Scenario: Reading the tool list
- **WHEN** a client lists the tools
- **THEN** each tool has a description and a schema for its arguments,
  including which are optional and their formats

### Requirement: Accounts
A tool SHALL list the household's accounts with name, type, current balance,
and whether it is archived. It SHALL leave out archived accounts unless asked
to include them.

#### Scenario: Listing accounts
- **WHEN** a client asks for the accounts
- **THEN** each open account is returned with its name, type and the
  balance the Accounts page shows

#### Scenario: Including archived accounts
- **WHEN** a client asks for the accounts including archived ones
- **THEN** archived accounts are returned too, marked as archived

### Requirement: Categories
A tool SHALL list the household's categories as a tree: each category with
its parent, its budget kind (monthly, yearly, yearly on a date, or bills),
and whether it is a tab or tab group.

#### Scenario: A parent with subcategories
- **WHEN** "Groceries" has subcategories "Supermarket" and "Market"
- **THEN** both are returned under "Groceries"

### Requirement: A month's budget
A tool SHALL return a month's envelopes with the same figures as the Budgets
page: per pot its rule or "no rule", Filled, Spent, Available and Autofill's
proposal, with bills' paid and unpaid state, plus what Income categories
brought in, To assign, the shortfall, the money
waiting for a category and the month's totals. Before the start month it
SHALL say envelopes haven't started and return the month's spending per
category.

#### Scenario: Current month
- **WHEN** a client asks for this month's budget
- **THEN** each pot's Filled, Spent, Available and proposal match the
  Budgets page, along with To assign, the shortfall and the totals

#### Scenario: A parent covers its subcategories
- **WHEN** "Groceries" covers its subcategories and they have spending
- **THEN** the subcategories' spending counts in "Groceries"'s Spent and
  isn't counted a second time in the totals

#### Scenario: Yearly budgets
- **WHEN** the household has Yearly pots
- **THEN** each one is returned with its year amount, what was filled of it
  this year and what it holds

#### Scenario: Before the start
- **WHEN** a client asks for a month before the start month
- **THEN** the tool says envelopes start in the start month and returns
  that month's spending per category

### Requirement: Search transactions
A tool SHALL search the household's transactions by date range, account,
category (including its subcategories), uncategorized only, payee or notes
text, and amount range. Results SHALL be newest first, each with date,
amount, payee, account, category and notes, and marked when split or a
transfer.

#### Scenario: Searching by payee
- **WHEN** a client searches for "albert heijn" in October 2026
- **THEN** every October transaction whose payee contains "Albert Heijn" is
  returned, ignoring case, newest first

#### Scenario: Uncategorized
- **WHEN** a client searches for uncategorized transactions
- **THEN** only transactions without a category are returned

### Requirement: Search results come in pages
A search SHALL return at most 50 transactions by default and at most 200 when
asked for more. When more match, it SHALL return a cursor that fetches the
next page, and the total number of matches.

#### Scenario: Many matches
- **WHEN** 320 transactions match a search
- **THEN** the first 50 are returned, with the total of 320 and a cursor for
  the next page

#### Scenario: The last page
- **WHEN** a client fetches the page that holds the last match
- **THEN** no cursor is returned

### Requirement: One transaction
A tool SHALL return one transaction by id with everything the search gives,
plus its split parts (each with amount and category), its transfer
counterpart's account, and whether its category was confirmed or guessed.

#### Scenario: A split transaction
- **WHEN** a client asks for a supermarket payment split into groceries and
  household goods
- **THEN** the transaction is returned with both parts and their amounts

### Requirement: The month overview
A tool SHALL return a month's overview with the same figures as the Overview
page: balances, money in and out, budget progress, bills, and what needs
attention.

#### Scenario: The current month
- **WHEN** a client asks for this month's overview
- **THEN** its figures match the Overview page for this month

### Requirement: Spending report
A tool SHALL return the spending report for a range of months: per category
and month what went out, with totals, income and the averages the Reports
page shows.

#### Scenario: A year of spending
- **WHEN** a client asks for spending from 2026-01 to 2026-10
- **THEN** each category's spending per month is returned with the totals
  and averages the Reports page shows for that range

#### Scenario: A range too long
- **WHEN** a client asks for a range longer than the Reports page allows
- **THEN** the call returns an error saying how long a range can be

### Requirement: Forecast and what's coming up
A tool SHALL return the Everyday forecast for a number of days ahead (90 when
not given): the projected balance by day and the items coming up, each with
date, amount, name and whether it is late.

#### Scenario: Coming up
- **WHEN** a client asks for the forecast
- **THEN** the projected balances and the bills, installments, expected items
  and budgets coming up are returned, the same as the Forecast page

### Requirement: Year plan against actuals
A tool SHALL return a year's Current budget plan with, per budget, its year
total and what was actually spent, plus planned income, the year totals and
where the year is heading, as the Year view shows. Drafts SHALL NOT be
returned.

#### Scenario: This year
- **WHEN** a client asks for the 2026 plan
- **THEN** each budget's year total and actual spending are returned, with
  the year totals and where the year is heading

### Requirement: Net worth history
A tool SHALL return net worth at the end of each month for a number of months
back (12 when not given), in total and per tier, as the net worth report
shows. The current month SHALL report today's figure.

#### Scenario: The last year
- **WHEN** a client asks for net worth history without a number of months
- **THEN** net worth at each of the last 12 month ends is returned, the
  current month as of today

#### Scenario: Less history than asked
- **WHEN** the household's first transaction is from 5 months ago and a
  client asks for 12 months
- **THEN** the 6 months there is data for are returned

### Requirement: Loans
A tool SHALL list the household's loans with the account, principal,
interest rate, installment, the balance still owed, the next installment's
date and the last installment's date.

#### Scenario: A mortgage
- **WHEN** the household has a mortgage with a schedule
- **THEN** it is returned with what is still owed and when the next and last
  installments fall

### Requirement: Tabs
A tool SHALL list the household's tabs with their balance, worded as who owes
whom rather than signed, and since when each is open.

#### Scenario: Someone owes us
- **WHEN** a friend's tab shows they owe 30 euro since 3 November
- **THEN** the tab is returned as "owes you 30.00 EUR", open since
  2026-11-03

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

### Requirement: Buffers and buffer money in a month's budget
The month's budget tool SHALL also return buffer money and planned money, and
for each buffer its goal, balance and how far it is below its goal, with the
same figures as the Budgets page.

#### Scenario: The emergency budget through MCP
- **WHEN** a client asks for this month's budget and "Emergency budget" is
  3,200.00 below its 10,000.00 goal
- **THEN** the result marks "Emergency budget" a buffer with balance
  6,800.00, goal 10,000.00 and 3,200.00 below, along with buffer money and
  planned money

### Requirement: Conditions in a month's budget
The month's budget tool SHALL return each pot's condition, with its buffer,
percentage, whether it holds in that month and, while it holds, the reduced
amount. The rule's amount SHALL stay the full one, and the proposal SHALL be
the reduced one when it holds.

#### Scenario: Halved through MCP
- **WHEN** a client asks for this month's budget while "Spending money", which
  tops up to 400.00, is halved
- **THEN** its condition says Emergency budget, 50%, holding and 200.00, its
  rule still says 400.00, and its proposal is the reduced one
