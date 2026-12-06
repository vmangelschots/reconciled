# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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

## REMOVED Requirements

### Requirement: Budget tile
**Reason**: There are no limits to total. The tile shows the envelopes'
figures instead.
**Migration**: See "Envelopes tile".

### Requirement: Budget pace
**Reason**: Pots have no pace. Spending ahead of the month shows in the
pot's balance.
**Migration**: None.

### Requirement: Category warnings follow the month's pace
**Reason**: Replaced by pots below zero, because a pot can only run out,
not get ahead of a pace.
**Migration**: See "Pots below zero".

### Requirement: Yearly warnings
**Reason**: Yearly pots carry their money and have no pace or target
states.
**Migration**: See "Pots below zero" and "By date pots still short".
