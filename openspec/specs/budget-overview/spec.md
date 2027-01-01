# budget-overview Specification

## Purpose

The Budgets page's overview answers whether the month is going well, what
needs attention, and where each budget stands, for every kind of budget.

## Requirements

### Requirement: Budget headline
The Budgets page's month view SHALL open with a headline showing To assign
as its main figure, the shortfall when there is one, the money waiting for
a category when there is any, and the viewed month's total Filled and Spent
across the pots, with Fill all. Its figures SHALL equal the Overview's
envelopes tile. The month view's headline SHALL NOT show a year total; year
totals belong to the Year view (see the `year-plans` capability).
To assign SHALL always be today's figure; in a month other than the
current one the headline SHALL label it "Today".

#### Scenario: Same figures as the Overview
- **WHEN** in January To assign is 1,240.00, there is no shortfall, 85.00
  waits for a category, and the pots were filled 3,130.00 and spent 2,410.00
- **THEN** the headline shows "€1,240 to assign", "€85 waiting for a
  category" and "€3,130 filled · €2,410 spent"

#### Scenario: Money on tabs
- **WHEN** open tabs hold 45.00 owed to the household and 15.00 it owes
- **THEN** the headline says "Includes €30 on tabs", which links to the
  open tabs; with no open tabs it says nothing about them

#### Scenario: Another month
- **WHEN** it is January, To assign is 1,240.00 and the user views March
- **THEN** the headline shows "€1,240 to assign" labelled "Today"

#### Scenario: Short
- **WHEN** To assign is -200.00 and "Medical" is at -120.00
- **THEN** the headline shows "-€200 to assign" in the critical colour and
  "€320 short"

#### Scenario: No limits yet
- **WHEN** no pot has a rule
- **THEN** the headline shows To assign and says to open a pot from its
  menu to give it a rule

### Requirement: Needs a look
The page SHALL list the envelope and bill warnings of the Overview's Needs
attention panel for the viewed month, with the same rules, order and
wording, and SHALL leave the section out when there are none. Clicking an
item SHALL open that pot's sheet, or for the shortfall, stay on the page.
Rows in the list SHALL keep their place.

#### Scenario: Over and due soon
- **WHEN** on 24 October "Medical" is at -120.00 and "Property tax" is still
  80.00 short of 400.00 due on 1 November
- **THEN** Needs a look lists both, and both also stay in their place in the
  list

#### Scenario: A missed bill
- **WHEN** on 28 November Spotify, due on the 21st, was missed
- **THEN** Needs a look lists "Spotify missed"

#### Scenario: Nothing to show
- **WHEN** nothing needs a look
- **THEN** the section isn't shown

### Requirement: One list of budgets
The page SHALL list every pot in one list in category order, with
subcategories under their parent whatever their rule. A subcategory whose
parent isn't listed SHALL read "Parent / Sub". Tab groups and tabs SHALL NOT
be listed.

#### Scenario: Mixed kinds under one parent
- **WHEN** "Car" groups its subcategories "Fuel" (Top up to), "Repairs"
  (Yearly) and "Insurance" (By date)
- **THEN** all three are listed under "Car"

#### Scenario: A Bills subcategory
- **WHEN** "Home" groups its subcategories "Energy" (Top up to) and
  "Internet" (Bills)
- **THEN** both are listed under "Home"

#### Scenario: Yearly categories outside the budgeted period
- **WHEN** the start month is January 2027 and the user views December 2026
- **THEN** no pots are listed, and a note says envelopes start in January
  2027 and offers to go there

#### Scenario: Rows don't move with spending
- **WHEN** "Groceries" goes below zero
- **THEN** it stays in its place in the list

#### Scenario: Changing kind doesn't move a row
- **WHEN** the user switches "Clothing" from Top up to to Yearly
- **THEN** it stays in its place in the list

### Requirement: Month overrides are marked
A pot whose rule has its own amount for the viewed month SHALL say so in its
caption.

#### Scenario: A December override
- **WHEN** "Groceries" tops up to 1,000.00 for December only, and the user
  views December
- **THEN** its caption says "Top up to €1,000 · this month only"

### Requirement: Rows without their own budget
A subcategory of a covering parent SHALL show what it spent in the month
and the pot it spends from, without Filled or Available. A grouping parent
SHALL show the totals of the pots under it, its own pot included. Its own
pot SHALL be listed first under it as "<Parent> (direct)" when it has a
fill, spending or a balance.

#### Scenario: A covered subcategory
- **WHEN** "Food" covers its subcategories and "Takeout" spent 50.00
- **THEN** "Takeout" shows "€50 spent" and "From Food"

#### Scenario: A parent that is only a group
- **WHEN** "Home" groups its subcategories "Energy" and "Water", filled
  300.00 and 40.00, and nothing was booked on "Home" itself
- **THEN** "Home" shows "€340" filled as the sum of its pots, and no
  "Home (direct)" row

#### Scenario: Booked on the parent
- **WHEN** "Home" groups its subcategories and 25.00 was spent on "Home"
  itself
- **THEN** "Home (direct)" is listed under "Home" as a pot without a rule,
  at -25.00

### Requirement: Categories without a budget collapse
Income categories SHALL be collapsed at the end of the list into one
"Income" row with their count and what they brought into To assign in the
month. The row SHALL expand to list them. There SHALL be no "No pot" row.

#### Scenario: Two without a budget
- **WHEN** "Salary" brought in 4,200.00 and "Child benefit" 180.00 in
  January
- **THEN** the list ends with "Income (2)" and "€4,380 in", and expanding
  it lists both

### Requirement: Uncategorized in the list
The list SHALL end with the month's uncategorized spending, linking to Review.
Transfers, value adjustments, tabs and split transactions themselves SHALL NOT
count, as in the budgets capability.

#### Scenario: Uncategorized spending
- **WHEN** the month has 42.00 in uncategorized spending
- **THEN** the list ends with "Uncategorized", "€42 spent" and a link to Review

### Requirement: Budget sheet
Choosing "Open <name>" in a pot, parent group, Income or subcategory row's
menu SHALL open a sheet with that category's figures for the month, its
rule editor and the viewed month's transactions. A Bills pot's sheet SHALL
show its bill list instead of the editor, and collapse the transactions to
"N transactions in <Month>", which opens them. It SHALL open from the side,
or from the bottom on a phone. Saving SHALL close it and briefly highlight
the row.

#### Scenario: Set a limit from the sheet
- **WHEN** the user opens "Groceries" from its menu, changes its Top up to
  amount and saves
- **THEN** the sheet closes, a toast confirms it, and the row shows the new
  rule and is highlighted

#### Scenario: A parent's transactions
- **WHEN** the user opens "Food", whose pot its subcategories spend from
- **THEN** the sheet lists the month's transactions in "Food" and its
  subcategories

#### Scenario: Fix a category from the sheet
- **WHEN** the user changes a transaction's category in the sheet
- **THEN** the sheet's rows and the page's figures refresh

#### Scenario: A yearly budget shows the viewed month
- **WHEN** the user opens "Clothing" (Yearly) in July
- **THEN** the sheet shows its July figures, what was filled of its yearly
  amount so far this year, and July's transactions, saying which month

#### Scenario: Rename from the sheet
- **WHEN** the user wants to rename the category
- **THEN** the sheet links to the category settings

#### Scenario: A Bills sheet stays short
- **WHEN** the user opens "Streaming" in November, which has 4 transactions
- **THEN** the sheet shows its bills and "4 transactions in November",
  which lists them when chosen

### Requirement: Removing from the budget sheet
The editor SHALL offer Remove rule for a pot with a rule, and a Bills
sheet SHALL also offer it next to Edit bills. When the viewed month has its
own amount, the editor SHALL offer Use default, or Remove <Month>'s amount
without a default. Either action SHALL close the sheet with a toast saying
what changed and highlight the row, which stays in its place; Use default's
toast SHALL offer Undo.

#### Scenario: Remove a budget from the sheet
- **WHEN** the user opens "Groceries", chooses Remove rule and confirms
- **THEN** the sheet closes, a toast says "Groceries" has no rule now, and
  its row reads "No rule", keeps its Filled and Available and is
  highlighted

#### Scenario: Remove a Bills budget from the sheet
- **WHEN** the user opens "Streaming" and chooses Remove rule next to Edit
  bills, then confirms
- **THEN** the sheet closes and "Streaming" is listed in its place as a pot
  without a rule

#### Scenario: Use the default for a month
- **WHEN** the user opens "Groceries" in December, which tops up to 1,000.00
  for December only and to 800.00 otherwise
- **THEN** the editor offers "Use default (€800)", and choosing it closes
  the sheet, and the toast says "Groceries tops up to €800 in December." with
  Undo

#### Scenario: Undo Use default
- **WHEN** the user chooses Undo on that toast
- **THEN** December's amount for "Groceries" is 1,000.00 again

#### Scenario: No default to use
- **WHEN** "Gifts" has 50.00 for December only and no default
- **THEN** the editor offers "Remove December's amount" instead

### Requirement: Budgets on a phone
On a phone, the headline and Needs a look SHALL be one block above the list.
Each row SHALL show its name and Available on the first line, and its rule,
Filled and Spent beneath. Tapping the name SHALL open its transactions,
tapping Filled SHALL edit the fill, tapping the row's menu SHALL open it,
and tapping elsewhere on the row SHALL open the sheet.

#### Scenario: A phone-width screen
- **WHEN** the user opens Budgets at 390px wide
- **THEN** no row scrolls sideways, tapping a row's name opens its
  transactions, and tapping its Available opens the sheet from the bottom

#### Scenario: Filling on a phone
- **WHEN** the user taps "Medical"'s Filled on a phone
- **THEN** a number field opens for the fill, with the keyboard for numbers

### Requirement: No categories yet
With no categories, the Budgets page SHALL link to the category settings to
add one.

#### Scenario: First visit
- **WHEN** a new household opens Budgets
- **THEN** it says there are no categories yet and links to /categories

### Requirement: Editing a month with its own limit
When the viewed month has its own limit, the editor SHALL start with "This
month only" ticked, so saving a new amount changes that month and not the
default.

#### Scenario: Change December's own limit
- **WHEN** "Groceries" has a default of 400.00 and 600.00 for December, and
  the user opens it in December, enters 650 and saves
- **THEN** December's limit is 650.00 and the default stays 400.00

#### Scenario: Change the default from an ordinary month
- **WHEN** the user opens "Groceries" in November, which has no limit of its
  own, enters 450 and saves
- **THEN** the default is 450.00

### Requirement: Month and Year views
The Budgets page SHALL have a Month | Year switch in its header. Month SHALL
be the page as it is, with the month switcher; Year SHALL show the year
plans with a year switcher instead. The page SHALL open on Month unless
the address names the Year view, and the switch SHALL keep the viewed
month's year.

#### Scenario: From October to the year
- **WHEN** the user views October 2026 and switches to Year
- **THEN** the Year view shows 2026, and switching back shows October 2026

#### Scenario: A link to the Year view
- **WHEN** the user opens a link to the Year view of 2027
- **THEN** the Budgets page opens on Year, showing 2027

### Requirement: Plan the rest of the year
For the current month, the month view SHALL offer "Plan the rest of the
year", which opens the Year view of the current year on a new draft
copied from Current, from next month. In December it SHALL NOT be offered.

#### Scenario: Correcting in June
- **WHEN** on 14 June 2027 the user chooses "Plan the rest of the year"
- **THEN** the Year view of 2027 opens on a new draft "Rest of 2027" from
  July

### Requirement: Plan next year nudge
From 1 November, the month view's headline for the current month SHALL
offer "Plan <next year>", which opens the Year view of next year. Once
next year has a draft, it SHALL offer "Continue planning <next year>"
with the most recently changed draft's name, opening that draft. It SHALL
NOT show once a draft of next year has been applied.

#### Scenario: Mid-November
- **WHEN** on 16 November 2026 the user opens the Budgets page and 2027 has
  no drafts
- **THEN** the headline offers "Plan 2027", which opens the Year view of 2027

#### Scenario: Already planning
- **WHEN** 2027 has draft "Lean"
- **THEN** the headline offers "Continue planning 2027 · Lean", which opens
  "Lean"

#### Scenario: Planned
- **WHEN** a draft of 2027 has been applied
- **THEN** the headline offers neither

### Requirement: Envelope verdict
The headline SHALL state a verdict. For the current month or a later one it
SHALL say "All filled", or how many pots are still below their proposal,
and how many pots are below zero. For a past month it SHALL say how much
was short at its end, or that nothing was.

#### Scenario: Pots to fill
- **WHEN** January has three pots below their proposal and none below zero
- **THEN** the headline says "3 pots to fill"

#### Scenario: Everything filled
- **WHEN** every pot is at or above its proposal and none is below zero
- **THEN** the headline says "All filled"

#### Scenario: A pot below zero
- **WHEN** every pot is filled but "Medical" is at -120.00
- **THEN** the headline says "1 pot below zero"

#### Scenario: A finished month
- **WHEN** the user views a past month that ended with a 150.00 shortfall
- **THEN** the headline says "Ended €150 short"

### Requirement: Choosing a rule
The editor SHALL offer the rules and Income in one choice, with No rule
for a pot that is only filled by hand or by covering what was spent. A
parent's editor SHALL offer "Make one pot for <Parent>" or "Split into
subcategory pots" (see the `envelopes` capability).

#### Scenario: Making a pot Income
- **WHEN** the user opens "Salary" and picks Income
- **THEN** saving asks first when it has fills, and afterwards "Salary" is
  listed under "Income"

#### Scenario: Splitting from the sheet
- **WHEN** the user opens "Food", which covers "Takeout", and chooses
  "Split into subcategory pots"
- **THEN** a dialog shows each pot's balance after splitting, and after
  confirming "Takeout" is listed under "Food" as its own pot

### Requirement: Pot rows
A pot's row SHALL show its name with its rule in words beneath, and the
viewed month's Filled, Spent and Available in three columns, always with
their cents. Available SHALL be in the critical colour below zero. A By date pot's caption SHALL also
give its next due date, and a pro-rated Yearly pot's caption its full amount
and start month.

#### Scenario: A pot with money left
- **WHEN** "Groceries" tops up to 800.00 and in February was filled 612.00,
  spent 700.00 and has 100.00 available
- **THEN** its row shows "Top up to €800", "€612.00", "€700.00" and
  "€100.00"

#### Scenario: A pot below zero
- **WHEN** "Medical" adds 150.00 a month and has -120.00 available
- **THEN** its Available shows "-€120.00" in the critical colour

#### Scenario: A yearly pot
- **WHEN** "Clothing" is 1,200.00 a year
- **THEN** its caption reads "€1,200 a year"

#### Scenario: A pro-rated pot
- **WHEN** "Clothing" has 300.00 to fill in 2026, from a full 1,200.00
- **THEN** its caption also shows "of €1,200 · from Oct"

#### Scenario: A By date pot
- **WHEN** "Property tax" is 400.00 due on 1 November
- **THEN** its caption reads "€400 by 1 Nov"

#### Scenario: Save up to
- **WHEN** "Electricity" saves 300.00 a month up to 1,600.00
- **THEN** its caption reads "€300 a month up to €1,600"

#### Scenario: No rule
- **WHEN** "Gifts" has no rule
- **THEN** its caption reads "No rule"

### Requirement: What a row puts first
In a pot's row, Available SHALL be the strongest figure. Spent SHALL be in
the main ink once something was spent and muted at zero. Filled SHALL be
quieter than both until it is hovered or edited. On a wide screen the pot's
menu SHALL show only while the row is hovered or the menu has focus; on a
phone it SHALL always show.

#### Scenario: Reading a row
- **WHEN** "Groceries" was filled 612.00, spent 700.00 and has 100.00
  available
- **THEN** "€100.00" is the boldest figure, "€700.00" is in the main ink and
  "€612.00" is quieter

#### Scenario: Nothing spent yet
- **WHEN** nothing was spent from "Clothing" this month
- **THEN** its Spent "€0.00" is muted

### Requirement: Editing Filled in place
A pot's Filled SHALL be a field in the row. Enter or leaving the field SHALL
save it, Escape SHALL cancel, and Tab SHALL go to the next pot's Filled. A
saved fill SHALL update To assign and the row's Available at once. Next to
the field, the pot's menu SHALL offer Autofill and Move.

#### Scenario: Typing through the list
- **WHEN** the user types 800 in "Groceries"'s Filled and presses Tab
- **THEN** the fill is saved, To assign drops by the difference, and the
  next pot's Filled has the focus

#### Scenario: Escape
- **WHEN** the user types 900 and presses Escape
- **THEN** the fill keeps its old value

### Requirement: A buffer's row
A buffer's row SHALL show a "Buffer" label beside its name and its rule as
usual in its caption. Below its goal it SHALL add a label with the amount
below, such as "€3,200 below goal", in the secondary colour. Its Available
SHALL stay the pot's balance.

#### Scenario: At its goal
- **WHEN** "Emergency budget" saves 500.00 a month up to 10,000.00 and holds
  10,000.00
- **THEN** its row shows the "Buffer" label, its caption reads "€500 a month
  up to €10,000" and Available shows "€10,000.00"

#### Scenario: Below its goal
- **WHEN** "Emergency budget" holds 6,800.00
- **THEN** its row adds a "€3,200 below goal" label in the secondary colour

### Requirement: Marking a category as saving
A category's budget sheet SHALL offer "Counts as saving", for money out that
builds wealth rather than being spent, such as pension contributions. A loan's
payment category SHALL instead say that its installments' principal counts
as saving, without the toggle. The toggle SHALL be saved with the sheet's
Save.

#### Scenario: Pension
- **WHEN** the user opens "Pension", turns on Counts as saving and saves
- **THEN** a toast confirms it, and Reports counts its money out as saving

#### Scenario: The mortgage payment category
- **WHEN** the user opens "Housing / Mortgage", the payment category of
  "Mortgage"
- **THEN** the sheet says "The principal of Mortgage's installments counts
  as saving" and offers no toggle

### Requirement: A row's name opens its transactions
Clicking the name of a pot, parent group, subcategory or income row SHALL
open Transactions on All accounts, filtered to the viewed month and to the
transactions that make up the row's Spent (or, for income, its money in):
- a pot whose subcategories spend from it: the pot and those subcategories
- a parent group: the parent and all its subcategories
- a parent's own pot inside its group: the parent alone
- a subcategory or income category: that category alone

#### Scenario: A pot
- **WHEN** the user views December 2026 and clicks "Groceries"
- **THEN** Transactions opens on All accounts with category "Groceries" and
  1-31 December 2026 as the dates, listing its transactions from every
  account

#### Scenario: A pot its subcategories spend from
- **WHEN** "Food"'s subcategories "Restaurants" and "Snacks" spend from its
  pot and the user clicks "Food"
- **THEN** the list shows the month's transactions in "Food", "Restaurants"
  and "Snacks", with Include subcategories on

#### Scenario: A subcategory that spends from its parent
- **WHEN** the user clicks "Restaurants", listed as spending from "Food"
- **THEN** the list shows only the month's transactions in "Restaurants"

#### Scenario: A parent's own pot
- **WHEN** "Home" is a group whose subcategories have pots of their own,
  and "Home" also has a pot of its own listed inside the group
- **THEN** clicking the group's name lists "Home" and all its
  subcategories, and clicking the pot's name lists only "Home"

#### Scenario: Back to Budgets
- **WHEN** the user goes back from that list
- **THEN** Budgets shows the same month as before

### Requirement: Every row has a menu
Every pot, parent group, subcategory and income row SHALL have a menu. It
SHALL offer "Open <name>", which opens the row's budget sheet, and
"Transactions in <Month>", which does what clicking the name does. A pot's
menu SHALL keep its other actions.

#### Scenario: Opening a sheet from the menu
- **WHEN** the user opens "Groceries"'s menu and chooses "Open Groceries"
- **THEN** Groceries' budget sheet opens

#### Scenario: A row that had no menu
- **WHEN** the user opens the menu of "Restaurants", which spends from
  "Food"
- **THEN** it offers "Open Restaurants" and "Transactions in <Month>" and
  nothing else

### Requirement: Marking a buffer in the budget sheet
A pot's budget sheet SHALL offer "Buffer", saying it is money kept aside, not
to spend, and that other pots can fill less while it is below its goal. On a
pot without a Save up to or Top up to rule, turning it on SHALL switch the
rule editor to Save up to. The sheet's Save SHALL mark the pot, together with its rule, and
confirm it with a toast.

#### Scenario: Marking the emergency budget
- **WHEN** the user opens "Emergency budget", which saves 500.00 a month up
  to 10,000.00, turns on Buffer and saves
- **THEN** a toast confirms "Emergency budget is a buffer now" and its row
  shows the Buffer label

#### Scenario: A pot without a maximum
- **WHEN** the user opens "Gifts", which has no rule, and turns on Buffer
- **THEN** the rule editor switches to Save up to, and saving 0.00 a month up
  to 2,000.00 makes "Gifts" a buffer with a goal of 2,000.00

#### Scenario: Turned on and off again
- **WHEN** the user opens "Gifts", which has no rule, turns on Buffer and turns
  it off again
- **THEN** the rule editor is back to no rule and there is nothing to save

### Requirement: Editing a condition in the rule editor
For Top up to, Add each month and Save up to, the rule editor SHALL offer one
optional line: "While [buffer] is below its goal, fill [Half | A quarter |
Nothing | Custom]", where Custom takes a percentage from 0 to 99. It SHALL be
saved with the sheet's Save. It SHALL only be offered when the household
has a buffer other than the pot itself.

#### Scenario: Adding the condition
- **WHEN** the user opens "Spending money", picks "Emergency budget" and
  Half, and saves
- **THEN** a toast confirms it and the row's caption mentions the condition

#### Scenario: A custom percentage
- **WHEN** the user picks Custom and enters 75
- **THEN** the rule is saved to fill 75% while the buffer is below its goal

#### Scenario: No other buffer
- **WHEN** the household has no buffer, or only the pot itself is one
- **THEN** the rule editor doesn't offer the line

### Requirement: A conditioned pot's caption and label
A pot with a condition SHALL keep its full amount in its caption and add
"halved", "paused" or "N%" with "while <buffer> is below goal". While the
condition holds in the viewed month, its row SHALL show a "Halved", "Paused"
or "N%" label in the secondary colour, and its sheet's proposal line SHALL
add the same word.

#### Scenario: Halved
- **WHEN** "Spending money" tops up to 400.00 at 50% and Emergency budget was
  below its goal at the end of last month
- **THEN** its caption reads "Top up to €400 · halved while Emergency budget
  is below goal", its row shows a "Halved" label, and its sheet says
  "Proposal for December: €200 (halved)"

#### Scenario: Not halved
- **WHEN** Emergency budget was at its goal
- **THEN** its caption reads the same, without the label

#### Scenario: Paused
- **WHEN** "Hobbies" fills 0% while Emergency budget is below goal, and it
  is
- **THEN** its caption reads "Adds €100 a month · paused while Emergency
  budget is below goal" and its row shows a "Paused" label

### Requirement: Unmarking a buffer that others depend on
When pots have a condition on a buffer, saving its sheet with Buffer turned off
SHALL first list those pots and say they will no longer fill less and their
condition is removed, with Unmark and Cancel. When the rule switch in the same
Save also asks first, one dialog SHALL say both. Cancel SHALL return to the
sheet with its changes.

#### Scenario: Two pots depend on Emergency budget
- **WHEN** "Spending money" and "Hobbies" have a condition on Emergency
  budget and the user turns off Buffer in its sheet and saves
- **THEN** a dialog says "Hobbies and Spending money will no longer fill
  less; their condition is removed", and only Unmark removes the buffer and
  the conditions

#### Scenario: One pot
- **WHEN** only "Spending money" depends on Emergency budget, and the user
  saves with Buffer turned off
- **THEN** the dialog says "Spending money will no longer fill less; its
  condition is removed"

### Requirement: One Save for the budget sheet
The budget sheet SHALL have one Cancel and one Save, in a bar at its bottom
that stays visible while the sheet scrolls. They SHALL cover the rule with its
condition, the bills being edited, Buffer and Counts as saving. The bar SHALL
show while one of these differs from what is saved, and while bills are being
edited. Cancel SHALL put them all back and leave the sheet open.

#### Scenario: Nothing changed
- **WHEN** the user opens "Groceries"
- **THEN** the sheet shows no Save or Cancel

#### Scenario: Two changes, one Save
- **WHEN** the user changes "Pension"'s amount to 250.00, turns on Counts as
  saving and saves
- **THEN** both are saved, the sheet closes and one toast confirms it

#### Scenario: A toggle waits for Save
- **WHEN** the user turns on Counts as saving and chooses Cancel
- **THEN** the toggle is off again, nothing was saved, the sheet stays open and
  the bar is gone

#### Scenario: Changed back by hand
- **WHEN** the user changes an amount from 400.00 to 450.00 and back to 400.00
- **THEN** the bar is gone

#### Scenario: A long sheet
- **WHEN** the user changes the amount and scrolls down to the transactions
- **THEN** Cancel and Save are still in view

### Requirement: The budget sheet saves everything or nothing
Save SHALL store all of the sheet's changes together. When any of them is
refused, none SHALL be stored, and the sheet SHALL stay open with the changes
and say why.

#### Scenario: One part is refused
- **WHEN** the user changes an amount and turns on Counts as saving, and the
  server refuses Counts as saving
- **THEN** the amount isn't saved either, a message says why, and the sheet
  still shows both changes

#### Scenario: Unmark and switch in one go
- **WHEN** "Emergency budget" is a buffer and the user turns off Buffer, picks
  Add each month and saves
- **THEN** it is no longer a buffer and adds its amount each month

### Requirement: Unsaved changes in the budget sheet
Closing the sheet, or following a link in it to another sheet or page, with
unsaved changes SHALL first ask "Discard your changes to <name>?", with Keep
editing and Discard. Without unsaved changes it SHALL NOT ask.

#### Scenario: Closing by accident
- **WHEN** the user changes "Groceries"' amount and taps outside the sheet
- **THEN** a dialog asks "Discard your changes to Groceries?", and Keep editing
  returns to the sheet with the new amount still filled in

#### Scenario: Discard
- **WHEN** the user chooses Discard
- **THEN** the sheet closes and "Groceries" keeps its saved amount

#### Scenario: Following a link
- **WHEN** the user turned on Counts as saving and chooses "Rename or move in
  Categories"
- **THEN** the same dialog asks first, and Discard opens Categories

#### Scenario: Only looking
- **WHEN** the user opens "Groceries", changes nothing and closes it
- **THEN** it closes at once

### Requirement: Separate actions next to unsaved changes
Autofill and changing a transaction's category SHALL keep working at once and
SHALL keep the sheet's unsaved changes. Remove rule, Use default, making one
pot and splitting SHALL be unavailable while the sheet has unsaved changes,
saying to save or cancel them first.

#### Scenario: Autofill while editing
- **WHEN** the user changed the amount and chooses Autofill
- **THEN** the pot is filled by its saved rule, and the changed amount is still
  there to save

#### Scenario: Remove rule while editing
- **WHEN** the user changed the amount
- **THEN** Remove rule can't be chosen until the change is saved or cancelled

### Requirement: The budget sheet's header stays in view
The category's name, its rule caption and the close button SHALL stay at the
top of the budget sheet while the rest scrolls, both from the side and from the
bottom on a phone. The month's figures SHALL scroll with the rest.

#### Scenario: Scrolling on a phone
- **WHEN** the user opens "Groceries" on a phone and scrolls to its
  transactions
- **THEN** "Groceries" and the close button are still in view
