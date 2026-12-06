# Spec Delta

## MODIFIED Requirements

### Requirement: A Bills category holds its bills
A pot with the Bills rule SHALL hold a list of bills, each with a day
of the month from 1 to 31, a name and an amount above zero. A bill SHALL
count from the month it starts in and, when it ends, through its last
month. Autofill SHALL top the pot up to the total of the bills that count
in the month (see the `fill-rules` capability). A Bills pot with no bills
SHALL have no proposal.

#### Scenario: Streaming's budget
- **WHEN** "Streaming" is a Bills pot with Netflix 17.99 on the 5th,
  Disney+ 11.99 on the 8th and Spotify 10.99 on the 21st, and ended last
  month at 0.00
- **THEN** its proposal for the month is 40.97

#### Scenario: A bill added in November
- **WHEN** the user adds Spotify to "Streaming" in November 2026
- **THEN** November and later count Spotify, and October's proposal for
  "Streaming" doesn't include it

#### Scenario: A bill without an amount
- **WHEN** the user saves a bill with an amount of 0.00
- **THEN** the system rejects it

### Requirement: Switching to or from Bills drops the old amounts
Switching a pot to Bills SHALL delete its monthly amounts, or its yearly
amounts and history. Switching a Bills pot to another rule SHALL delete its
bills. Either way the pot SHALL keep its fills and balance. When there is
something to delete, the Budgets page SHALL ask for confirmation in a dialog
first, saying what will be removed, as for the other rules.

#### Scenario: Monthly to Bills
- **WHEN** "Streaming" tops up to 45.00 and the user switches it to Bills
- **THEN** a dialog says the 45.00 monthly amount will be removed, and
  after confirming "Streaming" has no amounts and no bills yet, and keeps
  its balance

#### Scenario: Bills to monthly
- **WHEN** "Streaming" has three bills and the user switches it to Top up
  to
- **THEN** a dialog says its 3 bills will be removed

### Requirement: Bill warnings in Needs attention
Needs attention SHALL list each missed bill in the chosen month as
"<bill> missed", with its category, day and amount beneath, opening the
Budgets page on that month. Bills that are due soon or not seen SHALL NOT
be listed. A Bills pot that is over SHALL NOT be listed for that reason; a
negative pot is listed as any pot is (see the `overview` capability).

#### Scenario: Spotify missed
- **WHEN** on 28 November Spotify of 10.99, due on the 21st, has not been
  paid
- **THEN** Needs attention lists "Spotify missed" with "Streaming · due
  21 Nov · €11"

#### Scenario: Not seen yet
- **WHEN** on 23 November Spotify, due on the 21st, has not been paid
- **THEN** Needs attention doesn't list it

### Requirement: The bill bar
A Bills pot's sheet SHALL show a bar with one segment per bill, sized by the
bill's amount and filled by its state: paid, paid over and paid under in
the positive colour, due soon lightly filled, not seen in the warning
colour, missed in the critical colour, upcoming unfilled. When the
category is over, the bar SHALL end with a solid segment in the critical
colour for the amount beyond the bills, never wider than the bills
together. It SHALL show no pace marker.

#### Scenario: Segments follow the amounts
- **WHEN** "Mortgage" has bills of 1,050.00 and 420.00
- **THEN** the first segment is two and a half times as wide as the second

#### Scenario: Paid in full and over
- **WHEN** both bills of "Spending money" are paid and it is 50.00 over
- **THEN** its bar shows two positive segments and a critical one for
  50.00

#### Scenario: Far over
- **WHEN** "Streaming" has 40.97 of bills and is 500.00 over
- **THEN** the critical segment is as wide as the three bills together

#### Scenario: Not over
- **WHEN** a payment pays no bill but the category is not over
- **THEN** the bar has no critical segment for it

### Requirement: A Bills row on the Budgets page
A Bills row SHALL show Filled, Spent and Available as any pot does (see the
`budget-overview` capability). Its caption SHALL say how many bills are
paid, then the most pressing other bill: missed, else not seen, else the
next one due. When the pot is over, the caption SHALL end with how much,
in the critical colour.

#### Scenario: Two of three paid
- **WHEN** on 19 November Netflix and Disney+ are paid and Spotify of 10.99
  is due on the 21st
- **THEN** the "Streaming" row's caption says "2 of 3 paid · Spotify due
  21 Nov"

#### Scenario: All paid
- **WHEN** every bill of "Streaming" is paid and nothing else was spent
- **THEN** the caption says "All paid"

#### Scenario: A missed bill
- **WHEN** Spotify is missed
- **THEN** the caption says "2 of 3 paid · Spotify missed"

### Requirement: Bills in the budget sheet
The sheet of a Bills pot SHALL show the bill bar and list the viewed month's
bills once, in order of their day, each with its day, name, amount and
state, the payment's date for a paid bill, or its difference. Edit bills
SHALL turn that list into editable lines, with the rule switch, an Add bill
line, the total per month and the hint that a bill's day is the day it
usually leaves the account, and Save and Cancel turn it back. The rule
editor SHALL offer Bills as one of its rules.

#### Scenario: The Streaming sheet
- **WHEN** the user opens "Streaming" on 19 November
- **THEN** the sheet lists "5 Netflix €17.99 Paid 5 Nov", "8 Disney+
  €11.99 Paid 9 Nov" and "21 Spotify €10.99 In 2 days", once, without
  editable lines

#### Scenario: Add a bill
- **WHEN** the user chooses Edit bills, adds "Spotify", day 21, 10.99 to
  "Streaming" and saves
- **THEN** "Streaming" has three bills and tops up to 40.97 a month

#### Scenario: A loan category has no prompts
- **WHEN** a payment of "Mortgage" is 35.00 of insurance that pays no
  loan bill
- **THEN** the sheet shows no "To review" block and no Edit bills, and
  the bar shows the 35.00 over

### Requirement: A loan category isn't budgeted by hand
A loan category SHALL NOT take another rule, rule amounts or manual bills.
Its pot SHALL top up to its loans' installments in the month. Spending in
it beyond its loan bills SHALL count as over.

#### Scenario: No limit on Mortgage
- **WHEN** the user tries to give "Mortgage" a Top up to rule
- **THEN** the system rejects it, saying the loans set its pot

#### Scenario: Insurance in Mortgage
- **WHEN** "Mortgage"'s loan bills total 1,470.00 and a 35.00 insurance
  payment is also categorized "Mortgage"
- **THEN** "Mortgage" is 35.00 over

## REMOVED Requirements

### Requirement: Bills in the month's totals
**Reason**: There are no monthly limit totals any more. A Bills pot's fills
count in the month's fills like any pot's.
**Migration**: The month's headline shows To assign, the shortfall, and the
month's fills and spending (see the `budget-overview` capability).
