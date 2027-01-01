# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
