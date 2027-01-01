# Spec Delta

## MODIFIED Requirements

### Requirement: Bills in the budget sheet
The sheet of a Bills pot SHALL show the bill bar and list the viewed month's
bills once, in order of their day, each with its day, name, amount and
state, the payment's date for a paid bill, or its difference. Edit bills
SHALL turn that list into editable lines, with the rule switch, an Add bill
line, the total per month and the hint that a bill's day is the day it
usually leaves the account; the sheet's Save stores them and its Cancel turns
the list back. While bills are being edited, To review SHALL be hidden. The rule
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

#### Scenario: Cancel editing bills
- **WHEN** the user chooses Edit bills, changes Netflix to 19.99 and chooses
  Cancel
- **THEN** the sheet lists Netflix at 17.99 again, without editable lines, and
  stays open

#### Scenario: Bills and a toggle together
- **WHEN** the user chooses Edit bills, adds "Spotify", turns on Counts as
  saving and saves
- **THEN** both are saved with the one Save

#### Scenario: To review waits
- **WHEN** "Streaming" has a payment to review and the user chooses Edit bills
- **THEN** To review is hidden until the bills are saved or cancelled
