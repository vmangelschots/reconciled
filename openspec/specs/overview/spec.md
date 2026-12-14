# Overview Specification

## Purpose
The overview is the app's home page. For one account and one month it
answers "how are we doing?" at a glance: balance, spending against the
budget, what needs attention, where the balance is heading, and recent
activity.

## Requirements

### Requirement: Overview header actions
The overview's header SHALL offer Import, opening the Import page.

#### Scenario: Import from the overview
- **WHEN** the user selects Import in the overview's header
- **THEN** the Import page opens

### Requirement: Balance tile
The overview SHALL show the total current balance of the active
accounts, and their net change in the chosen month: money in minus money
out, without transfers, tabs or value adjustments. The change SHALL name
the month ("in September") when it isn't the current month, where it
says "this month". A positive change SHALL show with "+" in the positive
colour. When the chosen month isn't the current one, the balance SHALL
be labelled "Today".

#### Scenario: Balance and this month's change
- **WHEN** "Revolut" holds 2,140.00 and "Crelan" 1,342.00, and in October
  they received +2,400.00 and spent 1,190.00 outside transfers and tabs
- **THEN** the tile shows €3,482 and "+€1,210 this month"

#### Scenario: A past month
- **WHEN** the user switches to September, when the accounts received
  +2,400.00 and spent 2,100.00
- **THEN** the tile shows the balance labelled "Today" and "+€300 in
  September"

#### Scenario: A transfer between accounts changes nothing
- **WHEN** in October 500.00 moves from "Revolut" to "Crelan" and nothing
  else happens
- **THEN** the total balance and the month's change are unchanged

#### Scenario: A value adjustment is not a change
- **WHEN** in October the only activity is a +15,000.00 value adjustment
  on "House"
- **THEN** the month's change is +€0

### Requirement: Needs attention
The overview SHALL list what needs action, each item linking to where
it is fixed, in this order: guesses to review (to Review), uncategorized
transactions with this month's uncategorized spending (to Review), a
lasting shortfall (to Budgets), pots below zero (to Budgets on the chosen
month), By date pots still short (to Budgets on the chosen month), missed
bills (to Budgets on the chosen month), missed loan payments (to the loan's
schedule), bank connections to reconnect (to Settings), then a stale import
(to Import, or to Settings for a linked account). When nothing needs
attention, the panel SHALL show one line saying everything is in order.

#### Scenario: Everything that needs attention
- **WHEN** on 24 October 12 guesses wait for review, 4 transactions are
  uncategorized with 213.00 of uncategorized spending this month, there was
  a shortfall at the end of August and September and it is 310.00 today,
  "Medical" is at -120.00, "Property tax" is still 80.00 short of 400.00 due
  on 1 November, the "Mortgage" payment of 2 October was not seen, and
  "Crelan" was last imported on 12 October
- **THEN** the panel lists "12 guesses to review", "4 uncategorized
  (€213 this month)", "Short €310 for 2 months", "Medical €120 below
  zero", "Property tax €80 short, due in 8 days", "Mortgage: payment of
  2 Oct not seen" and "Crelan: last import 12 days ago", in that order

#### Scenario: A missed bill after the yearly warnings
- **WHEN** on 28 November "Car tax" is 50.00 short of its due date on
  5 December and Spotify, due on the 21st, was missed
- **THEN** the panel lists "Car tax €50 short, due in 7 days" and then
  "Spotify missed"

#### Scenario: Category items open the right month
- **WHEN** the user switches to September and selects "Medical €30 below
  zero"
- **THEN** the Budgets page opens on September

#### Scenario: Nothing to do
- **WHEN** nothing waits for review, nothing is uncategorized, nothing is
  short, no pot is below zero or short of its due date, no bill or loan
  payment was missed and every account was imported in the last 7 days
- **THEN** the panel shows one line saying everything is in order

### Requirement: Stale import reminder
Needs attention SHALL show one stale-import line when any active account
was last imported or synced more than 7 days ago or never. Investment,
property and loan accounts SHALL NOT count, nor SHALL an account whose
connection has ended, which the reconnect line covers. With one such
account the line SHALL name it and say how long ago; with several it
SHALL say how many. The line SHALL open Import on that account, or on the
stalest one, or Settings when that account is linked to a bank.

#### Scenario: A week without an import
- **WHEN** today is 24 October, "Crelan" was last imported on 12 October
  and "Revolut" on 22 October
- **THEN** needs attention shows "Crelan: last import 12 days ago",
  opening Import on Crelan

#### Scenario: A recent import
- **WHEN** every account was last imported 2 days ago
- **THEN** no import item is shown

#### Scenario: Several stale accounts
- **WHEN** "Revolut" was last imported 9 days ago and "Crelan" never
- **THEN** needs attention shows "2 accounts not imported this week",
  opening Import on Crelan

#### Scenario: A house is never stale
- **WHEN** every everyday account was imported 2 days ago and "House"
  (property) was never imported
- **THEN** no import item is shown

#### Scenario: A sync counts as an import
- **WHEN** today is 24 October, "Crelan" was last imported from a file on
  2 October and last synced on 23 October
- **THEN** no import item is shown for "Crelan"

#### Scenario: A sync that stopped working
- **WHEN** today is 24 October, "Crelan" is linked to a bank, and its last
  successful sync was on 12 October
- **THEN** needs attention shows "Crelan: last sync 12 days ago", opening
  Settings

### Requirement: Bank reconnect reminder
Needs attention SHALL show a line for each bank connection whose consent
ends within 14 days or has ended, naming the bank and saying when. The line
SHALL open the bank connections in Settings.

#### Scenario: Consent ending soon
- **WHEN** Crelan's consent ends in 12 days
- **THEN** needs attention shows "Reconnect Crelan: 12 days left"

#### Scenario: Consent has ended
- **WHEN** Crelan's consent ended 3 days ago
- **THEN** needs attention shows "Reconnect Crelan: sync stopped 3 days
  ago" and no stale-import line for its accounts

#### Scenario: Plenty of time left
- **WHEN** Crelan's consent ends in 60 days
- **THEN** no reconnect line is shown

### Requirement: Recent transactions
The overview SHALL list the 8 most recent transactions across the active
accounts, as the banks list them (split transactions once), each with
its date, payee, category and amount. Value adjustments SHALL NOT be
listed. With more than one active account,
each row SHALL show its account's name. A transfer between two of the
user's active accounts SHALL be listed once, as "<from> → <to>" with the
amount moved and no sign colour. A covered entry SHALL be listed once, by
its cost, with "Paid by <Tab>" in place of the account name, whatever the
number of accounts. "View all" SHALL open the last-opened account's
transactions.

#### Scenario: Last eight
- **WHEN** the accounts have 30 transactions between them
- **THEN** the overview lists the 8 most recent, newest first, each with
  its account name, and a "View all" link to Transactions

#### Scenario: A transfer shows once
- **WHEN** the most recent movement is 500.00 from "Revolut" to "Crelan"
- **THEN** one row reads "Revolut → Crelan" with €500.00, and the
  matching +500.00 in Crelan is not listed separately

#### Scenario: A covered entry shows once
- **WHEN** the newest entry is Sarah paying 15.00 for "Sushi Palace" in
  "Takeout"
- **THEN** one row reads "Sushi Palace", "Takeout", -€15.00 with "Paid by
  Sarah" linking to her tab, and the tab half is not listed

#### Scenario: Value adjustments are left out
- **WHEN** the newest entry is a value adjustment on "House"
- **THEN** it is not listed, and the 8 rows are the most recent other
  transactions

### Requirement: Overview layout
On wide screens the overview SHALL show balance, budget and accounts as
a row of tiles. Below them, a main column SHALL hold the everyday money
chart, the category chart and then recent transactions, and a side column
SHALL hold needs attention, open tabs and then the net worth chart, so a
missing tabs panel leaves no gap.

#### Scenario: No tabs, no gap
- **WHEN** no tab exists on a wide screen
- **THEN** the side column holds needs attention and then net worth, and
  the main column is unaffected

### Requirement: Overview on a phone
On a phone the overview SHALL be one column in this order: balance,
budget, accounts, needs attention, open tabs, everyday money, category
chart, recent transactions, net worth.

#### Scenario: Phone order
- **WHEN** the overview is shown 390px wide
- **THEN** the panels follow the phone order with no sideways scrolling,
  and the last panel isn't hidden behind the tab bar

### Requirement: Panels load on their own
Each overview panel SHALL show a loading placeholder of its own until its
data arrives, and an error of its own when its data fails to load.

#### Scenario: One panel fails
- **WHEN** the category spending request fails
- **THEN** the category chart says it couldn't load, and every other
  panel still shows

### Requirement: Overview month
The overview SHALL show one month for every active account together. It
SHALL open on the current month, and a month switcher SHALL move between
months, but not past the current month. With no active account, the page
SHALL point the user to Accounts.

#### Scenario: Opens on this month for all accounts
- **WHEN** the user opens the overview on 24 October 2026 with the active
  accounts "Revolut" and "Crelan"
- **THEN** it shows October 2026 for both accounts, with no account
  picker

#### Scenario: No accounts yet
- **WHEN** there is no active account
- **THEN** the overview says there are no accounts yet and links to
  Accounts

### Requirement: Accounts tile
The overview SHALL show an Accounts tile listing each active account with
its current balance and how long ago it was last imported: "imported
today", "imported N days ago", or "No imports yet". The import line SHALL
use the warning colour when the last import is more than 7 days ago or
there is none. Each row SHALL open that account's transactions.

#### Scenario: Two accounts
- **WHEN** on 24 October "Revolut" has 2,140.00, last imported on 21
  October, and "Crelan" has 1,342.00, last imported on 12 October
- **THEN** the tile lists "Revolut €2,140 · imported 3 days ago" and
  "Crelan €1,342 · imported 12 days ago", the second in the warning
  colour

#### Scenario: A new account
- **WHEN** "Savings" has never been imported
- **THEN** its row says "No imports yet" in the warning colour

#### Scenario: Open an account
- **WHEN** the user selects "Crelan" in the tile
- **THEN** Crelan's transactions open

### Requirement: Overview across all accounts in one request
The system SHALL provide one endpoint that returns every overview figure
for a month across all active accounts:
- the total balance and each account's balance and last import date;
- the month's money in and out;
- the budget totals with outside-budget and uncategorized spending;
- the needs-attention counts and categories;
- the recent transactions.

It SHALL reject a missing or malformed month.

#### Scenario: Malformed month
- **WHEN** the overview is requested with month "2026-13"
- **THEN** the system rejects the request

#### Scenario: Archived accounts are left out
- **WHEN** "Old" is archived and holds 500.00
- **THEN** neither the total balance nor the account list includes it

### Requirement: Valued accounts in the Accounts tile
For an investment, property or loan account, the Accounts tile line
SHALL say when its value was last set ("value set 1 Oct", or "No value
set") instead of when it was last imported, never in the warning colour.

#### Scenario: A valued account
- **WHEN** "House" (property) was last set to a value on 1 October and
  never imported
- **THEN** its row says "value set 1 Oct" in the normal muted colour

### Requirement: Everyday money and net worth
When the active accounts span more than one tier, the Balance tile SHALL
be titled "Everyday" and its large figure SHALL be the Everyday tier's
total; the month change and "Today" label stay as in the Balance tile.
Under a divider it SHALL list each other tier that has
an active account, in tier order, with its total, then "Net worth" with
the total of all active accounts.

#### Scenario: Everyday, savings and a house
- **WHEN** the active accounts are "Revolut" (checking) 1,200.00,
  "Spaarrekening" (savings) 2,282.00 and "House" (property) 295,000.00
- **THEN** the tile is titled "Everyday" and shows €1,200, then lists
  Savings €2,282, Property €295,000 and Net worth €298,482

#### Scenario: A mortgage lowers net worth
- **WHEN** the accounts above also include "Mortgage" (loan) at
  -187,340.00
- **THEN** a Loans line of -€187,340 comes after Property, and Net worth
  is €111,142

#### Scenario: Only everyday accounts
- **WHEN** every active account is checking, cash, credit card or other
- **THEN** the tile is titled "Balance" with no tier lines, as before

#### Scenario: Archived accounts don't count
- **WHEN** the only property account is archived
- **THEN** there is no Property line and its balance is not in net worth

### Requirement: Debt is not shown as an alarm
Loan amounts and a negative net worth SHALL show with a minus sign in
the normal text colour, not in the critical colour.

#### Scenario: The Loans line
- **WHEN** the Loans tier totals -187,340.00
- **THEN** its line reads -€187,340 in the normal text colour

### Requirement: Missed loan payments
Needs attention SHALL list a loan when its latest installment that is
more than 5 days past its date has no matched payment and is not covered
by a balance correction. The line SHALL name the loan and that
installment's date, with the installment number, amount and paying
account beneath, in the critical colour, and open the loan's schedule at
it. A loan whose latest
such installment is matched or covered SHALL NOT be listed, even if an
earlier one was missed.

#### Scenario: A payment not seen
- **WHEN** today is 12 November and the "Mortgage" installment of 2
  November has no matched payment
- **THEN** needs attention shows "Mortgage: payment of 2 Nov not seen"
  with "Installment 2 of 300 · €944.22 from Crelan" beneath, opening the
  "Mortgage" schedule at that installment

#### Scenario: Still within the window
- **WHEN** today is 5 November and the 2 November installment has no
  matched payment yet
- **THEN** no loan item is shown

#### Scenario: A later payment matched
- **WHEN** the 2 October installment was missed but the 2 November one
  was matched
- **THEN** no loan item is shown

#### Scenario: Covered by a correction
- **WHEN** the 2 November installment has no matched payment, and the
  balance was corrected on 10 November
- **THEN** no loan item is shown

#### Scenario: A loan without a setup
- **WHEN** a loan account has no loan setup
- **THEN** it never shows a missed-payment item

### Requirement: Net worth change in the Balance tile
When the tile lists Net worth, it SHALL show below the figure the chosen
month's change: net worth at that month's end, or today, minus net worth
at the previous month's end, in history's figures. A rise SHALL use "+"
and the positive colour; a fall the secondary colour, never critical. It
SHALL be hidden at zero or without an earlier month end.

#### Scenario: A rise this month
- **WHEN** net worth rose by 1,240.00 since the end of last month
- **THEN** the row shows "+€1,240 this month" under the figure

#### Scenario: A past month
- **WHEN** the user switches to September and net worth fell 300.00 in it
- **THEN** the row shows "-€300 in September" in the secondary colour

#### Scenario: A real jump shows
- **WHEN** a house worth 295,000.00 got its first value this month, with
  no matching loan or payment
- **THEN** the row shows "+€295,000 this month"

#### Scenario: First month
- **WHEN** the history has no earlier month end
- **THEN** no change is shown

### Requirement: First run for a new household
While a household has no transactions, the Overview SHALL welcome it with Add your
accounts as the main action, then ways to bring in transactions by connecting a
bank or importing a file, and a way to restore a backup. It SHALL disappear once
the household has transactions.

#### Scenario: A new household's first sign-in
- **WHEN** a member of a new household opens the Overview
- **THEN** it says "Welcome. Let's set up your budget." with those actions

#### Scenario: After the first transactions
- **WHEN** the household's first transactions arrive
- **THEN** the Overview shows the normal tiles instead

### Requirement: Bank sync stopped reminder
When Enable Banking no longer accepts a household's credentials, Needs attention
SHALL show one line that opens the bank connections in Settings.

#### Scenario: Key no longer accepted
- **WHEN** a sync was refused because the household's key is no longer accepted
- **THEN** needs attention shows "Bank sync stopped: check your Enable Banking
  key", with no reconnect line caused by this

### Requirement: Envelopes tile
The overview SHALL show an envelopes tile with To assign as its figure, the
shortfall when there is one, the money waiting for a category when there is
any, and the chosen month's total Filled and Spent across the pots, linking
to Budgets on that month. Before the start month, or without one, the tile
SHALL show the month's spending and link to Budgets to start envelopes.

#### Scenario: A normal month
- **WHEN** in January To assign is 1,240.00, nothing is short, and the pots
  were filled 3,130.00 and spent 2,410.00
- **THEN** the tile shows "€1,240 to assign" and "€3,130 filled · €2,410
  spent"

#### Scenario: Short
- **WHEN** To assign is -200.00 and "Medical" is at -120.00
- **THEN** the tile shows "-€200 to assign" in the critical colour and
  "€320 short"

#### Scenario: Waiting for a category
- **WHEN** 85.00 waits for a category
- **THEN** the tile shows "€85 waiting for a category", linking to Review

#### Scenario: Not started yet
- **WHEN** no start month is set
- **THEN** the tile shows the month's spending and links to Budgets to
  start envelopes

### Requirement: Pots below zero
For the chosen month, Needs attention SHALL list each pot whose Available
at the month's end, or today for the current month, is below zero, as
"<pot> €N below zero", most euros below first.

#### Scenario: Two pots below zero
- **WHEN** "Groceries" is at -50.00 and "Medical" at -120.00
- **THEN** the panel lists "Medical €120 below zero" before "Groceries €50
  below zero"

#### Scenario: A past month
- **WHEN** the user switches to September, which "Medical" ended at -30.00
  and "Groceries" at 20.00
- **THEN** the panel lists "Medical €30 below zero" and not "Groceries"

### Requirement: By date pots still short
For the current month, Needs attention SHALL list each By date pot whose
due date is within 30 days from today and whose Available is below its
amount, as "<pot> €N short, due in N days". A pot below zero SHALL be listed
only once, among the pots below zero.

#### Scenario: Property tax
- **WHEN** on 24 October "Property tax" holds 320.00 of 400.00 due on
  1 November
- **THEN** the panel lists "Property tax €80 short, due in 8 days"

#### Scenario: Far off
- **WHEN** on 24 October "Car tax" holds 100.00 of 250.00 due on 15 March
- **THEN** "Car tax" is not listed

### Requirement: Buffer money falling needs attention
Needs attention SHALL list buffer money when it was lower at the end of each
of the last three finished months than at the month end before, saying
"Buffer money down €N in 3 months" with the fall over those months. It SHALL
come after a lasting shortfall and open Reports on the Liquidity view. It
needs four month ends from the start month on.

#### Scenario: Three falls in a row
- **WHEN** on 10 May buffer money was 16,000.00 at the end of January,
  15,600.00 at the end of February, 15,100.00 at the end of March and
  14,500.00 at the end of April
- **THEN** Needs attention lists "Buffer money down €1,500 in 3 months",
  linking to Reports' Liquidity view

#### Scenario: One month up
- **WHEN** buffer money rose at the end of March but fell at the end of
  February and April
- **THEN** it is not listed

#### Scenario: Too early
- **WHEN** envelopes started in March and it is 10 May
- **THEN** it is not listed

### Requirement: A buffer making pots fill less needs attention
Needs attention SHALL list each buffer whose condition holds for pots this
month, with how far it is below its goal and those pots with their word
(halved, paused or N%), such as "Emergency budget €3,000 below goal ·
Spending money halved". It SHALL come after buffer money falling and open
the buffer's sheet on Budgets. A buffer below its goal that no pot depends on
SHALL NOT be listed.

#### Scenario: Spending money halved
- **WHEN** Emergency budget ended last month 3,000.00 below its goal and
  "Spending money" fills 50% while it is
- **THEN** Needs attention lists "Emergency budget €3,000 below goal ·
  Spending money halved", opening Emergency budget's sheet

#### Scenario: Two pots
- **WHEN** "Hobbies" also fills 0% while it is
- **THEN** the item reads "Emergency budget €3,000 below goal · Hobbies
  paused, Spending money halved"

#### Scenario: Nobody depends on it
- **WHEN** Emergency budget is below its goal and no pot has a condition on
  it
- **THEN** it is not listed
