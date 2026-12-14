# Auto Categorization Specification

## Purpose

Auto-categorization guesses a category for each new transaction from how the
user categorized the same payee before. The user then confirms or corrects
those guesses on a Review page, payee by payee, instead of categorizing
every row by hand.

## Requirements

### Requirement: Guess a category from confirmed history
The system SHALL guess a transaction's category from the user's confirmed,
non-transfer transactions on any account with the same normalized payee
and the same direction (inflow or outflow). It SHALL pick the category used
most often, and on a tie the one used most recently. Normalizing SHALL
ignore case, digits, punctuation and extra whitespace. With no such history,
the transaction SHALL stay uncategorized.

#### Scenario: A repeat payee gets its usual category
- **WHEN** the user has confirmed "Groceries" on three outflows from
  "CARREFOUR MARKET 1234" and a new outflow from "Carrefour Market 0987"
  is categorized
- **THEN** it gets "Groceries"

#### Scenario: Most frequent category wins
- **WHEN** a payee's confirmed outflows are "Groceries" four times and
  "Household" once
- **THEN** a new outflow from that payee gets "Groceries"

#### Scenario: A tie goes to the most recent category
- **WHEN** a payee's confirmed outflows are "Groceries" twice and
  "Household" twice, and the latest of them is "Household"
- **THEN** a new outflow from that payee gets "Household"

#### Scenario: Inflows and outflows are matched separately
- **WHEN** a payee's only confirmed history is outflows in "Groceries" and
  a new inflow from that payee is categorized
- **THEN** the inflow stays uncategorized

#### Scenario: Unknown payee stays uncategorized
- **WHEN** a transaction's normalized payee matches no confirmed
  transaction
- **THEN** it stays uncategorized

### Requirement: History learns only from confirmed categories
Unconfirmed categories SHALL NOT count as history when guessing. Parts of
a split transaction SHALL NOT count as history either.

#### Scenario: A guess does not reinforce itself
- **WHEN** a payee's only categorized transaction has the unconfirmed
  category "Dining" and a new transaction from that payee is categorized
- **THEN** the new transaction stays uncategorized

#### Scenario: Parts are not history
- **WHEN** a payee's only categorized history is a "Restaurants" part of a
  split transaction, and a new transaction from that payee is categorized
- **THEN** the new transaction stays uncategorized

### Requirement: The categorizer only fills empty categories
The categorizer SHALL only set a category on a transaction that has none
and is not a transfer. It SHALL never change an existing category,
confirmed or not. It SHALL skip split transactions and their parts, and
the Review page SHALL NOT count them as uncategorized.

#### Scenario: An existing category is kept
- **WHEN** the categorizer runs over a transaction that already has the
  unconfirmed category "Transport"
- **THEN** its category stays "Transport"

#### Scenario: Transfers are skipped
- **WHEN** the categorizer runs over an account containing a transfer to
  "Savings"
- **THEN** the transfer stays a transfer with no category

#### Scenario: Splits are skipped
- **WHEN** the categorizer runs over a split transaction that has a part
  with no category
- **THEN** neither the split transaction nor that part gets a category,
  and neither is counted as uncategorized on the Review page

### Requirement: Guessed categories are unconfirmed and record their source
A category the categorizer sets SHALL be marked unconfirmed, with its
source: "history" or "ai". A category an assistant sets through the MCP
endpoint without confirming it SHALL be marked unconfirmed with source "ai"
and the assistant's short reason, if it gave one. A category the user
assigns or confirms SHALL be confirmed.

#### Scenario: A guess is unconfirmed
- **WHEN** the categorizer sets "Groceries" on a transaction from history
- **THEN** the transaction's category is "Groceries", unconfirmed, with
  source "history"

#### Scenario: An AI guess is unconfirmed
- **WHEN** the categorizer sets "Eating out" on a transaction from an AI
  guess
- **THEN** the transaction's category is "Eating out", unconfirmed, with
  source "ai"

#### Scenario: An assistant's unconfirmed category
- **WHEN** an assistant sets "Eating out" on a transaction through the MCP
  endpoint without confirming it, giving the reason "Payee is a pizzeria"
- **THEN** the transaction's category is "Eating out", unconfirmed, with
  source "ai", and the Review page shows it as an AI guess with that reason

#### Scenario: An assistant's unconfirmed category on a split part
- **WHEN** an assistant splits a transaction and leaves a part's
  "Household" category unconfirmed
- **THEN** that part shows the AI guess style in the ledger and is listed
  on the Review page until the user confirms or corrects it

### Requirement: Unconfirmed categories count like confirmed ones
Budgets and the dashboard SHALL count a transaction under its category
whether that category is confirmed or not.

#### Scenario: A guess counts toward its budget
- **WHEN** the categorizer sets "Groceries" on a -40.00 transaction this
  month and nobody has confirmed it yet
- **THEN** this month's "Groceries" spend includes the 40.00

### Requirement: Ledger marks guessed categories by source
The transaction ledger SHALL show an unconfirmed category differently from
a confirmed one: with an icon for its source and a different style for its
label, without widening the category column. A history guess and an AI
guess SHALL use different icons. In the ledger, picking a category for the
row confirms it, including picking the category it already has.

#### Scenario: A history guess is marked
- **WHEN** the ledger lists one transaction with an unconfirmed
  "Groceries" from history and one with a confirmed "Groceries"
- **THEN** only the first row shows the history icon and the guess style

#### Scenario: Re-picking a guess confirms it
- **WHEN** the user opens the picker on a row with an unconfirmed
  "Groceries" and presses Enter without typing
- **THEN** the row shows "Groceries" as confirmed

### Requirement: Review page groups guesses by payee
The system SHALL offer a Review page that lists every unconfirmed
transaction across all accounts, in groups that share a normalized payee,
a direction, a guessed category and a source. History groups SHALL come
first and AI groups after them, in their own section; within each, groups
SHALL be ordered by transaction count, largest first. Each group SHALL show
its payee, count, total amount, date span, account names, guessed category
and evidence.

#### Scenario: Guesses are grouped
- **WHEN** five unconfirmed outflows from Carrefour Market are guessed as
  "Groceries" and four from NMBS as "Transport"
- **THEN** the Review page shows a Carrefour Market group of 5 above an
  NMBS group of 4, each with its total, date span and accounts

#### Scenario: Different guesses for one payee are separate groups
- **WHEN** a payee has three unconfirmed rows guessed as "Groceries" and
  one guessed as "Household"
- **THEN** the Review page shows them as two groups

#### Scenario: AI guesses come after history guesses
- **WHEN** there is a history group of 2 and an AI group of 6
- **THEN** the history group is listed first, and the AI group is listed
  below it under an "AI guesses" heading

### Requirement: Review groups show their evidence
Each Review group SHALL state in visible text why its category was
guessed. For a history guess this is how many of the payee's earlier
confirmed transactions in that direction had that category, out of how
many in total. For an AI guess it SHALL say that the guess is by AI and
show the guessed category and the model's short reason.

#### Scenario: History evidence
- **WHEN** a payee has 8 confirmed outflows, 7 of them "Groceries", and a
  group of its new outflows is guessed as "Groceries"
- **THEN** the group shows that 7 of 8 earlier payments to that payee were
  Groceries

#### Scenario: AI evidence
- **WHEN** a group was guessed by AI as "Eating out" with the reason
  "Restaurant name"
- **THEN** the group says it is an AI guess for "Eating out" and shows
  "Restaurant name"

### Requirement: Confirm or correct a whole group
A Review group SHALL be confirmable in one action, which confirms the
guessed category on all of its transactions. Picking a different category
in the group's picker SHALL apply that category to all of its
transactions and confirm them. A resolved group SHALL leave the page at
once, and failure SHALL bring it back with an error.

#### Scenario: Confirm a group
- **WHEN** the user confirms the Carrefour Market group of 5 guessed as
  "Groceries"
- **THEN** all five transactions are confirmed "Groceries" and the group
  leaves the page

#### Scenario: Correct a group
- **WHEN** the user picks "Household" in the picker of a group of 3
  guessed as "Groceries"
- **THEN** all three transactions are confirmed "Household" and the group
  leaves the page

#### Scenario: A failed confirm brings the group back
- **WHEN** the user confirms a group and the save fails
- **THEN** the group shows again, unconfirmed, and an error message is
  shown

### Requirement: Correct a single transaction in a group
A Review group SHALL be expandable to list its transactions (date,
account, raw payee, amount and notes), each with its own category picker.
Picking a category there SHALL confirm only that transaction and remove it
from the group. The rest of the group stays unconfirmed.

#### Scenario: Fix one row of a mixed payee
- **WHEN** the user expands a Carrefour Market group of 5 guessed as
  "Groceries" and picks "Household" for one of its rows
- **THEN** that transaction is confirmed "Household", and the group shows
  4 transactions still guessed as "Groceries"

### Requirement: Review works from the keyboard
When the Review page opens with groups, focus SHALL be on the first
group's confirm control, or on its category picker when that group is an
AI guess or has no category. When a group leaves the page, focus SHALL
move to the equivalent control of the group that takes its place, or of
the previous group if it was the last. When that group is an AI guess or
has no category, focus SHALL go to its category picker instead, so
confirming a guess or picking a category always takes a deliberate step.

#### Scenario: Review a page of groups with Enter
- **WHEN** the Review page shows three history groups and the user presses
  Enter three times
- **THEN** all three groups are confirmed and the page shows its next work

#### Scenario: Focus stops before AI guesses
- **WHEN** the user confirms the last history group and an AI group comes
  next
- **THEN** focus moves to the AI group's category picker, not its confirm
  control, and pressing Enter opens the picker instead of confirming

#### Scenario: Focus stops before uncategorized rows
- **WHEN** the user confirms the last AI group and a "No category yet"
  group comes next
- **THEN** focus moves to that group's category picker

#### Scenario: A page with only uncategorized rows
- **WHEN** the Review page opens with only "No category yet" groups
- **THEN** focus is on the first group's category picker

### Requirement: Navigation shows the review count
The navigation SHALL include a Review entry that shows how many
transactions the Review page asks the user to act on: unconfirmed guesses
plus uncategorized transactions. It SHALL hide that count when there are
none. The count SHALL update after the user confirms guesses, picks
categories, or runs a backfill, and when the user navigates between pages.

#### Scenario: Count after an import
- **WHEN** an import commits with 14 guessed transactions and nothing else
  is unconfirmed or uncategorized
- **THEN** the Review entry shows 14

#### Scenario: The count includes uncategorized rows
- **WHEN** 14 unconfirmed guesses and 5 uncategorized transactions await
  review
- **THEN** the Review entry shows 19

#### Scenario: No count when nothing needs review
- **WHEN** every transaction has a confirmed category
- **THEN** the Review entry shows no count

### Requirement: Categorize uncategorized transactions from the Review page
The Review page SHALL offer to guess the categories of its uncategorized,
non-transfer transactions across all accounts, from history and, when AI
is configured, from AI. The action SHALL stay available with the "No
category yet" section, whether or not guess groups are shown. After the
run the page SHALL report how many got a category out of how many were
tried, split by source when AI contributed, and list the new guesses;
rows still without a category SHALL stay listed. When AI is configured
and nothing got a category, it SHALL offer to try again. With nothing
unconfirmed and nothing uncategorized, the page SHALL say there is
nothing to review and offer no backfill.

#### Scenario: Backfill existing transactions
- **WHEN** 40 transactions are uncategorized, 25 of them from payees with
  confirmed history, AI isn't configured, and the user chooses to guess
  their categories
- **THEN** those 25 get unconfirmed categories, the page reports 25 of 40,
  their groups are listed above the 15 that stayed without a category

#### Scenario: Backfill while guesses wait
- **WHEN** the page shows six guess groups and 30 uncategorized rows, and
  the user runs the backfill
- **THEN** the guess groups stay, the new guesses are added, and the rows
  still without a category stay listed below

#### Scenario: Backfill with AI
- **WHEN** AI is configured, 40 transactions are uncategorized, 25 of them
  match history, and the model guesses 10 of the other 15
- **THEN** the page reports 35 of 40, 25 from history and 10 by AI, and
  lists the history groups above the AI groups

#### Scenario: Nothing guessed with AI on
- **WHEN** AI is configured and a backfill of 40 transactions guesses none
- **THEN** the page says that no category could be guessed for the 40,
  keeps them listed, and offers to try again

#### Scenario: Nothing left to do
- **WHEN** nothing is unconfirmed and every non-transfer transaction has a
  category
- **THEN** the Review page says there's nothing to review and offers no
  backfill

### Requirement: Guess remaining payees with AI
When AI categorization is configured, the categorizer SHALL send the
transactions that history left uncategorized to an AI model after the
history pass, batched by normalized payee and direction rather than one
request per transaction. Each guess SHALL be one of the user's existing
categories or no guess. An AI guess SHALL be unconfirmed, with source "ai"
and the model's short reason.

#### Scenario: A new payee gets an AI guess
- **WHEN** AI is configured, "Bistro Lumiere" has no confirmed history, and
  the model guesses "Eating out" because it reads as a restaurant
- **THEN** the transaction's category is an unconfirmed "Eating out" with
  source "ai" and that short reason

#### Scenario: History runs first
- **WHEN** a payee has confirmed history for "Groceries"
- **THEN** its new transaction gets the history guess and is not sent to
  the AI model

#### Scenario: Repeat payees are sent once
- **WHEN** one categorizer run has four uncategorized outflows from
  "Bistro Lumiere 12", "BISTRO LUMIERE 34" and two other new payees
- **THEN** the AI model is asked about three payees, and both Bistro
  Lumiere transactions get the same guess

#### Scenario: The model may decline
- **WHEN** the model gives no guess for "PAYPAL *X123"
- **THEN** that transaction stays uncategorized

#### Scenario: Only real categories are accepted
- **WHEN** the model's answer names a category the user doesn't have
- **THEN** that transaction stays uncategorized

### Requirement: AI sees only what it needs
For each payee, the system SHALL send the AI model only the payee, its
notes, its amount and direction, plus the names of the user's categories.
It SHALL NOT send account names, balances, dates or other transactions'
data.

#### Scenario: Request contents
- **WHEN** a transaction from "Bistro Lumiere" on account "Checking" dated
  12 Oct for -48.00 with note "team lunch" is sent for a guess
- **THEN** the request contains "Bistro Lumiere", "team lunch", the amount
  and direction and the category names, and neither "Checking" nor the date

### Requirement: AI is optional and never blocks categorizing
Without an API key, with AI turned off for the instance, or with AI turned off for
the household, the categorizer SHALL use history only and report no error.
Imported transactions SHALL be saved before any guessing starts. The AI step SHALL
stop at a fixed deadline. If it fails, times out or returns an unusable answer, the
transactions it covered SHALL stay uncategorized, history guesses SHALL still be
saved, and the import or backfill SHALL complete.

#### Scenario: No key configured
- **WHEN** no API key is configured and an import commits
- **THEN** history guesses are made, nothing is sent to an AI model, and
  the import succeeds

#### Scenario: Household has AI turned off
- **WHEN** a household has AI turned off and an import commits
- **THEN** history guesses are made, nothing is sent to an AI model, and the
  import succeeds

#### Scenario: The AI request fails
- **WHEN** the AI request times out during an import commit
- **THEN** the import commits, history guesses are saved, and the rest of
  the transactions stay uncategorized

#### Scenario: AI slower than the deadline
- **WHEN** the AI model hasn't answered by the deadline
- **THEN** the guessing stops, the imported transactions are saved, and
  the import completes and reports that AI didn't respond

### Requirement: The AI outcome is reported
After a backfill, the Review page SHALL say when AI didn't respond, when
the API key was rejected, and how many payees AI couldn't guess. A rejected key
SHALL be reported as something for the person running the server to fix, without
naming the setting. A successful run with nothing declined SHALL add nothing.

#### Scenario: Declined payees are counted
- **WHEN** a backfill sends 15 payees to AI and the model declines 3
- **THEN** the result says 3 new payees couldn't be guessed

#### Scenario: Rejected key is named
- **WHEN** the API key is rejected during a backfill
- **THEN** the result says "AI isn't working right now. Tell the person who runs
  Reconciled.", and the history guesses are still listed

### Requirement: AI never guesses a tab
The AI model SHALL NOT be offered tab groups or tabs among the user's
categories, and an AI answer naming one SHALL be ignored. History SHALL
treat tabs like any other category, so a payee confirmed to a tab is
guessed to that tab again.

#### Scenario: Tabs are not sent to the AI
- **WHEN** AI is configured and the user has "Tabs / Jan" and "Groceries"
- **THEN** the request lists "Groceries" and neither "Tabs" nor "Jan"

#### Scenario: History learns a repayer
- **WHEN** a confirmed +30.00 from "JAN PEETERS" is "Tabs / Jan", and a new
  +20.00 from "JAN PEETERS" is imported
- **THEN** the new transaction gets an unconfirmed "Tabs / Jan" guess with
  source "history"

### Requirement: Each household chooses AI
Settings SHALL show an AI categorization section when the server has an API key,
with an on/off choice per household, off for new households. Turning it on SHALL
need confirmation, which SHALL say what is sent, to whom and that it applies to
all members. Turning it off SHALL need none. The system SHALL record who turned it
on and when.

#### Scenario: Off by default
- **WHEN** a new household opens Settings
- **THEN** AI categorization is off and nothing is sent to an AI model

#### Scenario: Turning it on
- **WHEN** a member turns AI on
- **THEN** a confirmation says "Reconciled will send payee names, payment notes,
  amounts and your category names to OpenAI, using the account of the person who
  runs this Reconciled. Account names, balances and dates aren't sent. This applies
  to everyone in your household.", and AI stays off until they confirm

#### Scenario: Turning it off
- **WHEN** a member turns AI off
- **THEN** it is off at once, with no confirmation

#### Scenario: The server has no API key
- **WHEN** the server has no API key
- **THEN** Settings shows no AI categorization section

#### Scenario: Review page with AI off
- **WHEN** a household has AI off and the server has an API key
- **THEN** the Review page says "Using your history only. AI suggestions can be
  turned on in Settings."

### Requirement: Review page lists uncategorized transactions by payee
The Review page SHALL list every uncategorized, non-transfer transaction
across all accounts in a "No category yet" section below the history and
AI guess groups. Its groups SHALL share a normalized payee and a
direction, and SHALL be ordered by transaction count, largest first, most
recent first on a tie. Each group SHALL show its payee, count, total
amount, date span and account names; it has no guessed category, evidence
or confirm action.

#### Scenario: Unmatched rows are grouped by payee
- **WHEN** three uncategorized outflows from Delhaize and one from Shell
  match neither history nor AI
- **THEN** the Review page lists a Delhaize group of 3 above a Shell group
  of 1 under "No category yet"

#### Scenario: Direction splits the groups
- **WHEN** a payee has two uncategorized outflows and one uncategorized
  inflow
- **THEN** the Review page shows them as an outflow group of 2 and an
  inflow group of 1

#### Scenario: Uncategorized rows come after the guesses
- **WHEN** the page shows a history group of 5, an AI group of 2 and an
  uncategorized group of 9
- **THEN** the uncategorized group is listed last, under "No category yet"

#### Scenario: A group shows where its rows came from
- **WHEN** a payee's three uncategorized rows span a Checking and a Joint
  account between 2 and 20 October
- **THEN** its group shows 3 transactions, both account names and that
  date span

### Requirement: Categorize a group that has no category
A group with no category SHALL have no confirm action. Picking a category
in the group's picker SHALL set that category on all of its transactions
and confirm them as manually categorized. The group SHALL leave the page
at once, and a failed save SHALL bring it back with an error.

#### Scenario: Categorize a whole payee
- **WHEN** the user picks "Groceries" for the Delhaize group of 3 under
  "No category yet"
- **THEN** all three transactions are confirmed "Groceries" and the group
  leaves the page

#### Scenario: A failed save brings the group back
- **WHEN** the user picks a category for a group with no category and the
  save fails
- **THEN** the group shows again, still uncategorized, and an error
  message is shown

#### Scenario: Categorizing here teaches history
- **WHEN** the user categorizes three uncategorized rows from a payee that
  had no categorized history
- **THEN** a later transaction from that payee is guessed from that
  history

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
