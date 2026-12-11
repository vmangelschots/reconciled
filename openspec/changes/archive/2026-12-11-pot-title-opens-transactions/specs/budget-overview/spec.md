## ADDED Requirements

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

## MODIFIED Requirements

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
