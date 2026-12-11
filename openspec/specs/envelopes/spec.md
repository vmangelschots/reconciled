# envelopes Specification

## Purpose
Envelopes give every category a pot of money that is really there.
They track what was filled into each pot, what was spent from it and what
it holds, against the money in the household's liquid accounts. The money
that is not in any pot is To assign.

## Requirements

### Requirement: Budget accounts
The budget accounts SHALL be the accounts of the Everyday and Savings tiers,
archived ones included. The budget money SHALL be their money plus the
balances of open tabs (see "Tabs count as budget money"), and SHALL always
equal the pots' balances, plus To assign, plus the money waiting for a
category. Investment, property and loan accounts SHALL NOT be budget
accounts.

#### Scenario: Checking and savings
- **WHEN** "Crelan" (checking) holds 2,400.00, "Spaarrekening" (savings)
  holds 10,000.00 and "Funds" (investment) holds 8,000.00
- **THEN** the budget accounts hold 12,400.00

#### Scenario: Moving to savings changes nothing
- **WHEN** 500.00 moves from "Crelan" to "Spaarrekening" as a transfer
- **THEN** no pot, To assign or waiting figure changes

### Requirement: Tabs count as budget money
A tab SHALL count as part of the budget money with its balance as the
`repayment-tabs` capability defines it: money someone owes the household
adds to it, money the household owes takes from it. Lending to a tab,
repaying one and recording what a tab's person paid for SHALL therefore not
make To assign go up or down by themselves; only the pot of a covered
entry's category spends.

#### Scenario: Lending to Jan
- **WHEN** 30.00 of a dinner paid from "Crelan" is put on the "Jan" tab
- **THEN** the budget money and To assign are unchanged, and "Jan"'s 30.00
  is part of the budget money

#### Scenario: Jan pays back
- **WHEN** Jan's 30.00 repayment comes into "Crelan" categorized "Tabs / Jan"
- **THEN** To assign is unchanged

#### Scenario: Sarah paid for takeout
- **WHEN** the user records that Sarah paid 15.00 for takeout in "Takeaway"
- **THEN** "Takeaway" has 15.00 more Spent, the budget money is 15.00 lower
  and To assign is unchanged

#### Scenario: Repaying Sarah
- **WHEN** the user pays Sarah 15.00 from "Crelan" categorized "Tabs / Sarah"
- **THEN** To assign is unchanged

#### Scenario: Never paid back
- **WHEN** Jan's 30.00 is settled outside the account into "Gifts"
- **THEN** "Gifts" has 30.00 more Spent and the budget money is 30.00 lower

### Requirement: A pot's balance
Every category SHALL spend from a pot, except Income categories and tabs
(see "Which pot a category spends from"). A pot's balance at the end of a
month SHALL be its fills from the start month through that month, minus
the net outflow from the start month through that month's last day of the
categories that spend from it. A month SHALL show each pot's Filled and
Spent in that month, and Available at its end.

#### Scenario: Groceries in January
- **WHEN** "Groceries" was filled 800.00 in January and spent 612.00
- **THEN** January shows Filled 800.00, Spent 612.00 and Available 188.00

#### Scenario: Left over carries on
- **WHEN** "Groceries" had 188.00 available at the end of January, and is
  filled 612.00 in February and spends 700.00
- **THEN** February shows Available 100.00

#### Scenario: A refund goes back into the pot
- **WHEN** "Medical" spends 120.00 and a 90.00 refund is categorized
  "Medical" in the same month
- **THEN** "Medical"'s Spent for the month is 30.00

### Requirement: A pot carries into the new year
A pot's balance SHALL carry from December into January like any other
month. No pot SHALL be emptied or reset at the turn of the year.

#### Scenario: Clothing at New Year
- **WHEN** "Clothing" has 300.00 available on 31 December 2027
- **THEN** it has 300.00 available before any fill in January 2028

### Requirement: Which pot a category spends from
A subcategory of a parent that covers its subcategories SHALL spend from
the parent's pot. Every other category SHALL spend from its own pot, except
an Income category, which SHALL change To assign, and a tab, which is
outside envelopes (see the `repayment-tabs` capability). Nothing
categorized SHALL spend from To assign directly.

#### Scenario: A subcategory spends from its parent
- **WHEN** "Household" covers its subcategories and 30.00 is spent in its
  subcategory "Cleaning"
- **THEN** "Household"'s Spent includes the 30.00

#### Scenario: A pot without a rule
- **WHEN** "Gifts" has no rule, its parent doesn't cover it, and 35.00 is
  spent in "Gifts"
- **THEN** "Gifts"'s Spent includes the 35.00 and To assign is unchanged

### Requirement: A parent covers its subcategories or groups them
A top-level category with subcategories SHALL either cover them, being one
pot for itself and all of them, or group them, each subcategory being its
own pot and the parent's own pot holding only what was booked on the parent
itself. Removing a parent's rule SHALL NOT change whether it covers.

#### Scenario: The rule goes, the pot stays
- **WHEN** "Food" covers "Takeout" and the user removes "Food"'s rule
- **THEN** "Food" still covers "Takeout", with the same fills and balance

### Requirement: A rule on a parent or on its subcategories
A parent with a rule SHALL cover its subcategories. The system SHALL reject
a rule on a subcategory of a covering parent, and covering while a
subcategory has a rule, naming the category that holds the rule.

#### Scenario: A parent with a rule
- **WHEN** "Food" has a rule and the user tries to give "Restaurant", its
  subcategory, a rule
- **THEN** the system rejects it, saying "Food" holds the rule

#### Scenario: Subcategories with rules
- **WHEN** "Home"'s subcategories "Energy" and "Water" have rules and the
  user tries to give "Home" a rule
- **THEN** the system rejects it, naming "Energy" and "Water"

### Requirement: Make one pot or split it
A grouping parent whose subcategories have no rule SHALL offer "Make one pot
for <Parent>", which SHALL make it cover them and add each subcategory's
fills into the parent's fill for the same month. A covering parent SHALL
offer "Split into subcategory pots", which SHALL make it group them; the
parent SHALL keep its fills, and each subcategory's pot SHALL count its
spending since the start month. Before splitting, a dialog SHALL show the
balance each pot will have.

#### Scenario: Making one pot
- **WHEN** "Car"'s subcategories "Fuel" (filled 200.00 in January) and
  "Maintenance" (filled 50.00) have no rule and the user makes one pot
- **THEN** "Car"'s January fill is 250.00 and "Car"'s balance is the sum of
  the three balances before

#### Scenario: Splitting
- **WHEN** "Food" covers "Takeout", which spent 180.00 since the start
  month, and the user splits it
- **THEN** the dialog says "Takeout" will be at -180.00, and after
  confirming "Takeout" is its own pot at -180.00 and "Food" keeps its fills

### Requirement: Income categories
A category SHALL be able to be an Income category instead of a pot. Money
in or out of an Income category SHALL change To assign. Subcategories of an
Income parent SHALL be Income too. A subcategory of a covering parent SHALL
NOT be Income. Making a pot Income SHALL first say that its fills are
removed and its balance goes back to To assign.

#### Scenario: Making Salary income
- **WHEN** "Salary" is a pot without a rule holding 4,200.00 from salaries
  and the user makes it Income
- **THEN** a dialog says its fills are removed and 4,200.00 goes back to
  To assign, and after confirming "Salary" has no pot

### Requirement: To assign
To assign SHALL be the budget accounts' money, minus every pot's balance
with the fills of every month including later months, minus the money
waiting for a category. Money in Income categories and money moving to or
from a non-budget account without a category SHALL change it.

#### Scenario: Salary comes in
- **WHEN** a 4,200.00 salary categorized "Salary", an Income category, comes
  into "Crelan"
- **THEN** To assign is 4,200.00 higher

#### Scenario: Filling next month early
- **WHEN** on 28 December To assign is 4,200.00 and the user fills January's
  pots with 3,100.00
- **THEN** To assign is 1,100.00, while December's pots are unchanged

#### Scenario: Into an investment account without a category
- **WHEN** 200.00 moves from "Crelan" to "Funds" as a transfer without a
  category
- **THEN** To assign is 200.00 lower

### Requirement: Money waiting for a category
The net flow of uncategorized transactions in the budget accounts, from
the start month on, SHALL be shown as waiting for a category and SHALL NOT
be in To assign or in any pot. Transfers between budget accounts, and split
transactions themselves, SHALL NOT count; a split's parts without a category
SHALL.

#### Scenario: An uncategorized salary
- **WHEN** a 4,200.00 inflow comes into "Crelan" without a category
- **THEN** 4,200.00 is shown as waiting for a category, and To assign is
  unchanged until it is categorized

#### Scenario: Categorized later
- **WHEN** that inflow is then categorized "Salary"
- **THEN** waiting goes down by 4,200.00 and To assign goes up by 4,200.00

### Requirement: A month's fill
Each pot SHALL have one fill per month, zero when not set. The user SHALL
be able to set it to any amount, also below zero, for any month from the
start month on, past, current or later. Changing a fill SHALL move the
difference between the pot and To assign. Months before the start month
SHALL reject fills.

#### Scenario: Typing a fill
- **WHEN** To assign is 1,000.00 and the user sets "Medical"'s January
  fill from 0.00 to 150.00
- **THEN** "Medical" has 150.00 more available and To assign is 850.00

#### Scenario: Lowering a fill
- **WHEN** the user lowers "Medical"'s January fill from 150.00 to 100.00
- **THEN** To assign is 50.00 higher

#### Scenario: Before the start
- **WHEN** the start month is January 2027 and the user tries to fill
  December 2026
- **THEN** the system rejects it

### Requirement: Autofill
A pot's menu SHALL offer Autofill, showing the amount its rule proposes for
the viewed month (see the `fill-rules` capability). Choosing it SHALL set
the month's fill to that amount. A pot without a rule SHALL offer Autofill
only when its proposal is above its fill.

#### Scenario: Autofill Groceries
- **WHEN** "Groceries" tops up to 800.00, had 188.00 available at the end of
  January, and February's fill is 0.00
- **THEN** its menu offers "Autofill (€612)", and choosing it sets
  February's fill to 612.00

#### Scenario: Autofill a pot without a rule
- **WHEN** "Gifts" has no rule, February's fill is 0.00 and it is at -35.00
- **THEN** its menu offers "Autofill (€35)", which brings it to 0.00

#### Scenario: Autofill again changes nothing
- **WHEN** the user chooses Autofill on "Groceries" a second time in
  February with nothing else changed
- **THEN** February's fill stays 612.00

### Requirement: A pot below its proposal is marked
In a month from the current month on, a pot whose fill is below its rule's
proposal SHALL be marked in its Filled cell. Hovering or tapping the mark
SHALL show how much is still to fill.

#### Scenario: Clothing not filled yet
- **WHEN** "Clothing" proposes 133.00 for July and is filled 0.00
- **THEN** its Filled cell is marked, saying 133.00 is still to fill

#### Scenario: A past month
- **WHEN** the user views a month before the current one
- **THEN** no Filled cell is marked

### Requirement: Fill all
The month view SHALL offer Fill all from the current month on, which SHALL
raise each pot's fill
that is below its proposal to the proposal, and SHALL NOT lower any fill.
Fill all SHALL fill even when To assign goes below zero. A toast SHALL say
how much was filled across how many pots, with Undo.

#### Scenario: Filling January
- **WHEN** To assign is 2,400.00 and January's proposals total 3,130.00 with
  nothing filled yet
- **THEN** Fill all fills 3,130.00 over the pots, and To assign is -730.00

#### Scenario: A pot filled more by hand
- **WHEN** the user had filled "Medical" with 200.00 and it proposes 150.00
- **THEN** Fill all leaves it at 200.00

#### Scenario: Pots without a rule
- **WHEN** "Gifts" has no rule and is at -35.00, and "Garden" has no rule
  and is at 20.00
- **THEN** Fill all raises "Gifts"'s fill by 35.00 and leaves "Garden" alone

#### Scenario: Undo
- **WHEN** the user chooses Undo on Fill all's toast
- **THEN** every fill it changed is back to what it was

#### Scenario: No Fill all in a past month
- **WHEN** the user views a month before the current one
- **THEN** the month view offers no Fill all, and its fills can still be
  typed

### Requirement: Sums in a Filled cell
A Filled cell SHALL accept a sum of amounts with `+`, `-`, `*`, `/` and
parentheses, worked out when the cell is saved and rounded to cents. A
cell that isn't a number or a sum SHALL keep its old fill and say so.

#### Scenario: A sum
- **WHEN** the user types "600+12" in "Groceries"'s Filled cell and presses
  Enter
- **THEN** the fill is 612.00

#### Scenario: Dividing a year
- **WHEN** the user types "1200/12"
- **THEN** the fill is 100.00

#### Scenario: Not a sum
- **WHEN** the user types "600+" and presses Enter
- **THEN** the fill stays what it was and the page says it couldn't read
  the amount

### Requirement: Move money between pots
A pot's menu SHALL offer Move. Move SHALL ask for an amount and a
destination: another pot or To assign. It SHALL lower the source's fill
for the viewed month by the amount and raise the destination's by the
same amount, in one step.

#### Scenario: From Clothing to Car
- **WHEN** in July the user moves 200.00 from "Clothing (Angela)" to "Car"
- **THEN** "Clothing (Angela)"'s July fill is 200.00 lower and "Car"'s is
  200.00 higher, and To assign is unchanged

#### Scenario: Back to To assign
- **WHEN** the user moves 50.00 from "Gifts" to To assign
- **THEN** "Gifts"'s fill is 50.00 lower and To assign is 50.00 higher

### Requirement: Cover a pot below zero
The menu of a pot below zero SHALL offer "Cover from…", which SHALL ask for
a source, another pot or To assign, and an amount that SHALL default to
what brings the pot back to zero. It SHALL move the amount from the source
into the pot as Move does.

#### Scenario: Cover Medical
- **WHEN** "Medical" is at -120.00 and the user covers it from "Gifts" with
  the amount offered
- **THEN** "Medical"'s fill is 120.00 higher, it is at 0.00, and "Gifts"'s
  fill is 120.00 lower

### Requirement: Undo instead of asking
Autofill, Fill all, Move and Cover from SHALL NOT ask for confirmation.
Each SHALL show a toast saying what it did, with Undo, which SHALL put
back every fill it changed. A Move that lowered a yearly amount SHALL show
its toast without Undo.

#### Scenario: Undo a move
- **WHEN** the user moves 200.00 from "Clothing (Angela)" to "Car" and
  chooses Undo on the toast
- **THEN** both fills are back to what they were

#### Scenario: No Undo after lowering
- **WHEN** the user moves 200.00 out of "Clothing (Angela)" with "Lower the
  yearly amount" ticked
- **THEN** the toast says the yearly amount is now 1,000.00 and offers no
  Undo

### Requirement: Moving out of a yearly pot can lower its amount
When the source of a Move is a Yearly pot, the dialog SHALL offer "Lower the
yearly amount by €N", unticked by default. Ticked, it SHALL lower the pot's
yearly amount for the viewed month's year by the amount moved. Other kinds
SHALL NOT offer it.

#### Scenario: Catching up later
- **WHEN** "Clothing (Angela)" is 1,200.00 a year, filled 600.00 by June,
  and in July 200.00 is moved out, unticked
- **THEN** its yearly amount stays 1,200.00 and Autofill proposes the 800.00
  still unfilled over July to December

#### Scenario: Lowering the budget
- **WHEN** the same move is made with the box ticked
- **THEN** its yearly amount for that year is 1,000.00

#### Scenario: Not for Top up to
- **WHEN** the user moves money out of "Groceries", which tops up to 800.00
- **THEN** the dialog offers no box to lower an amount

### Requirement: Pots and To assign may go negative
A pot's balance and To assign SHALL be allowed below zero. A negative pot
SHALL show its Available in the critical colour, and a negative To assign
SHALL show in the critical colour in the headline. Nothing SHALL be refilled
by itself.

#### Scenario: A medical bill before the refund
- **WHEN** "Medical" has 50.00 available and a 170.00 bill is paid from it
- **THEN** "Medical" shows -120.00 available in the critical colour

### Requirement: The shortfall
The shortfall at a moment SHALL be the amount To assign is below zero plus
the amounts every pot is below zero. The month view's headline SHALL show
it whenever it is above zero.

#### Scenario: Two parts
- **WHEN** To assign is -200.00, "Medical" is at -120.00 and every other pot
  is at zero or above
- **THEN** the shortfall is 320.00

#### Scenario: Nothing short
- **WHEN** To assign and every pot are at zero or above
- **THEN** no shortfall is shown

### Requirement: A lasting shortfall needs attention
Needs attention SHALL list the shortfall when there was a shortfall at the
end of each of the last two finished months. The line SHALL say "Short
€N for 2 months" with today's shortfall, or with the last month-end's when
there is none today. It SHALL open the Budgets page on the current month.

#### Scenario: Short at two month-ends
- **WHEN** on 10 April the shortfall was 180.00 on 28 February and 250.00 on
  31 March, and is 310.00 today
- **THEN** Needs attention lists "Short €310 for 2 months"

#### Scenario: Bridged in time
- **WHEN** the shortfall was 200.00 on 31 March, and on 28 February there
  was none
- **THEN** the shortfall is not listed

### Requirement: The start month
Envelopes SHALL count from a start month that the user chooses. Spending,
income and fills before it SHALL NOT be in any pot or in To assign's
history. The month view SHALL show it at the end of the list and let the
user move it; it SHALL NOT be cleared. Moving it later SHALL ask first, then
delete the fills before the new start month.

#### Scenario: Starting in January 2027
- **WHEN** the start month is January 2027 and "Groceries" spent 500.00 in
  December 2026
- **THEN** that 500.00 is in no pot's Spent

#### Scenario: Moving the start later
- **WHEN** January 2027 has fills and the user moves the start month to
  February 2027
- **THEN** a dialog says January's fills will be removed, and they are
  removed only after confirming

#### Scenario: No clearing
- **WHEN** envelopes start in January 2027 and the user tries to clear the
  start month
- **THEN** the system rejects it

### Requirement: Switching over to envelopes
Without a start month, the Budgets page SHALL show the switch-over instead
of the month view. It SHALL ask for the start month and, for each monthly
budget, whether it tops up to or adds its amount, Top up to first. It SHALL
list the subcategory budgets under a parent with a budget, which are
removed. Every category without a budget SHALL become a pot without a rule,
except those made Income. All pots SHALL start empty.

#### Scenario: Switching in December
- **WHEN** on 6 December 2026 the user opens Budgets, picks January 2027,
  keeps Top up to for "Groceries" (800.00) and picks Add each month for
  "Medical" (150.00)
- **THEN** envelopes start in January 2027 with every pot empty, "Groceries"
  tops up to 800.00 and "Medical" adds 150.00 a month

#### Scenario: A cap is removed
- **WHEN** "Food" has a budget and its subcategory "Restaurant" a cap of
  100.00
- **THEN** the switch-over says "Restaurant"'s 100.00 budget is removed and
  it spends from "Food"

### Requirement: Income suggested at the switch-over
The switch-over SHALL list the categories that brought in more than they
spent in the twelve months before the start month, ticked, and make the
ticked ones Income.

#### Scenario: Income is suggested
- **WHEN** "Salary" and "Child benefit" brought in more than they spent in
  2026 and the user switches over to January 2027
- **THEN** both are listed ticked as Income, and after switching over they
  are Income categories and "Gifts", without a budget, is a pot without a
  rule

### Requirement: Months before the start
A month before the start month SHALL show, in place of the envelope table,
that envelopes start in the start month, with a link to it and to change
the start month.

#### Scenario: Looking back at November
- **WHEN** the start month is January 2027 and the user views November 2026
- **THEN** the page says envelopes start in January 2027 and links to it

### Requirement: Reserve pots
A pot SHALL be markable as a reserve, with a goal above zero. A reserve keeps
its rule, fills and balance like any pot. Income categories and pots inside
a covering parent's subcategories SHALL NOT be reserves. Unmarking a reserve
SHALL keep its fills and balance and drop its goal and links.

#### Scenario: The household buffer
- **WHEN** the user marks "Buffer", which saves 500.00 a month up to
  10,000.00, as a reserve with a goal of 20,000.00
- **THEN** "Buffer" is a reserve and still proposes 500.00 a month until it
  holds 10,000.00

#### Scenario: Unmarking
- **WHEN** the user unmarks "Buffer" as a reserve
- **THEN** it keeps its rule, fills and balance, and has no goal or linked
  accounts

#### Scenario: Income can't be a reserve
- **WHEN** the user tries to mark "Salary", an Income category, as a reserve
- **THEN** the system rejects it

### Requirement: A reserve's linked accounts
A reserve SHALL be linkable to active accounts outside the budget accounts,
such as Investments. A reserve's total SHALL be its balance plus the linked
accounts' balances. An account SHALL be linked to one reserve at most.
Archiving a linked account SHALL drop the link.

#### Scenario: A bond counts toward the buffer
- **WHEN** "Buffer" holds 10,000.00 and is linked to "Bond 2027", an
  investment account worth 10,000.00
- **THEN** the Buffer's total is 20,000.00

#### Scenario: A budget account can't be linked
- **WHEN** the user tries to link "Spaarrekening" (savings) to "Buffer"
- **THEN** the system rejects it, since its money is already in the budget

#### Scenario: The bond matures
- **WHEN** "Bond 2027" pays out 10,200.00 into "Spaarrekening" as an
  external transfer and the bond account is archived
- **THEN** the 10,200.00 is in To assign, the link is gone and the Buffer's
  total is its balance until the user fills it

### Requirement: A reserve below its goal
A reserve SHALL be below its goal while its total at the end of the viewed
month, or today in the current month, is under the goal. The amount below
SHALL be the goal minus the total.

#### Scenario: After a big repair
- **WHEN** 3,200.00 was spent from "Buffer", leaving it at 6,800.00 with
  "Bond 2027" at 10,000.00 and a goal of 20,000.00
- **THEN** "Buffer" is 3,200.00 below its goal

#### Scenario: Back at the goal
- **WHEN** "Buffer" is filled back up to 10,000.00
- **THEN** it is no longer below its goal

### Requirement: Free money
Free money at a date SHALL be the budget money minus what the non-reserve
pots hold above zero and minus the money waiting for a category. Earmarked
money SHALL be what the non-reserve pots hold above zero. A pot below zero
SHALL lower free money.

#### Scenario: Reserves are free
- **WHEN** the budget money is 22,000.00, non-reserve pots hold 6,000.00,
  "Buffer" holds 14,000.00, nothing waits, and To assign is 2,000.00
- **THEN** free money is 16,000.00 and earmarked money 6,000.00

#### Scenario: A pot below zero
- **WHEN** in the same month "Medical" goes to -120.00
- **THEN** free money is 15,880.00

#### Scenario: Paying out of a pot
- **WHEN** "Electricity" pays 1,200.00 out of the 1,200.00 it held
- **THEN** budget money and earmarked money both fall 1,200.00 and free
  money doesn't change
