# Spec Delta

## MODIFIED Requirements

### Requirement: Set monthly limit per category
The system SHALL allow the user to set the amount of a Top up to, Add each
month or Save up to rule (see the `fill-rules` capability), and to give it
a different amount for a specific month. The system SHALL reject such an
amount on a Yearly, By date, Bills or loan pot, a pot without a rule or
an Income category.

#### Scenario: Set a default limit
- **WHEN** the user sets "Groceries" to top up to 400.00
- **THEN** every month without its own amount proposes up to 400.00

#### Scenario: Override a single month
- **WHEN** the user sets 600.00 for "Groceries" for December only
- **THEN** December's proposal uses 600.00 and all other months continue to
  use 400.00

#### Scenario: No monthly limit on a yearly category
- **WHEN** the user tries to set a monthly amount on "Clothing", which is
  Yearly
- **THEN** the system rejects the request

### Requirement: Uncategorized transactions excluded from budgets
The system SHALL exclude uncategorized transactions from every pot's Spent,
and SHALL report the month's uncategorized spending separately, as well as
the money waiting for a category (see the `envelopes` capability).
Transfers between the user's accounts and value adjustments SHALL NOT count
as uncategorized spend. A split transaction SHALL NOT count as
uncategorized spend; its parts SHALL count toward their own categories, or
as uncategorized spend when they have none.

#### Scenario: Uncategorized spend is shown separately
- **WHEN** a month has 50.00 in uncategorized transactions
- **THEN** the month shows 50.00 as uncategorized spend, not counted in any
  pot's Spent

#### Scenario: Transfers are not uncategorized spend
- **WHEN** a month has 50.00 in uncategorized transactions and a -500.00
  transfer to "Savings"
- **THEN** the month shows 50.00 as uncategorized spend

#### Scenario: Split parts count toward their categories
- **WHEN** a month's only transaction is -60.00 split into -40.00
  "Groceries" and -20.00 with no category
- **THEN** "Groceries" shows 40.00 spent and the month shows 20.00 as
  uncategorized spend

#### Scenario: Value adjustments are not uncategorized spend
- **WHEN** a month has 50.00 in uncategorized transactions and a
  -8,000.00 value adjustment on "Funds"
- **THEN** the month shows 50.00 as uncategorized spend

### Requirement: Switching to or from monthly drops the old amounts
Switching a pot's rule SHALL keep its fills and its balance. Switching
between Top up to, Add each month and Save up to SHALL keep the amounts.
Switching from one of them to a yearly kind SHALL delete the monthly
amounts. Switching from a yearly kind to one of them SHALL delete the yearly
amounts and their history. When there are amounts to delete, the Budgets
page SHALL ask for confirmation in a dialog first, saying what will be
removed.

#### Scenario: Monthly to yearly
- **WHEN** "Clothing" tops up to 100.00 with a December amount, and the user
  switches it to Yearly
- **THEN** a dialog says the 100.00 monthly amount and 1 month amount will
  be removed, and after confirming "Clothing" keeps its fills and balance

#### Scenario: Yearly to monthly
- **WHEN** "Clothing" is Yearly with two years of history and the user
  switches it to Add each month
- **THEN** a dialog says its yearly amount and history will be removed

#### Scenario: Top up to Add each month
- **WHEN** "Medical" tops up to 150.00 and the user switches it to Add each
  month
- **THEN** it adds 150.00 a month, without asking

#### Scenario: Nothing to drop
- **WHEN** "Gifts" has no rule and the user switches it to Yearly
- **THEN** it switches without asking

### Requirement: A parent's budget covers its subcategories
A covering parent's pot SHALL be spent from by its own transactions and
those of all its subcategories, none of which have a pot of their own (see
the `envelopes` capability). A grouping parent SHALL be a group: its
subcategories' pots stand on their own, and its own pot holds only what was
booked on it.

#### Scenario: Subcategories count against the parent
- **WHEN** "Food" covers its subcategories and this month spent 50.00 directly, 480.00 in
  "Groceries" and 250.00 in "Restaurant"
- **THEN** "Food" shows 780.00 spent

#### Scenario: A yearly subcategory counts the same
- **WHEN** "Food" covers its subcategories and 400.00 was spent in its
  subcategory "Restaurant"
- **THEN** the 400.00 is in "Food"'s Spent, and "Restaurant" can't have a
  rule of its own

#### Scenario: A parent without a budget is a group
- **WHEN** "Household" groups its subcategories, 20.00 was booked on
  "Household" and 30.00 on "Cleaning"
- **THEN** "Cleaning" spends 30.00 from its own pot, and "Household"'s own
  pot 20.00

### Requirement: Remove a category's budget
The system SHALL let the user remove a pot's rule, whatever it is. Removing
it SHALL delete its rule amounts, yearly amounts and their history, and
bills, and SHALL leave a pot without a rule. Its fills, its balance and
whether a parent covers its subcategories SHALL NOT change. The system SHALL
reject removing the rule of a loan's payment category.

#### Scenario: Remove a monthly budget
- **WHEN** "Groceries" tops up to 400.00, has 120.00 available and the user
  removes its rule
- **THEN** "Groceries" is a pot without a rule, keeps its fills and still
  has 120.00 available

#### Scenario: Remove a yearly budget
- **WHEN** "Clothing" is Yearly with two years of history and the user
  removes its rule
- **THEN** "Clothing" has no yearly amounts in any year and keeps its fills

#### Scenario: Remove a Bills budget
- **WHEN** "Streaming" is a Bills pot with three bills and the user removes
  its rule
- **THEN** "Streaming" is a pot without a rule and has no bills

#### Scenario: A parent becomes a group
- **WHEN** "Food" covers its subcategories and the user removes its rule
- **THEN** "Food" still covers them as one pot without a rule, and only
  "Split into subcategory pots" makes it a group

#### Scenario: Not for a loan's category
- **WHEN** the user tries to remove the rule of "Mortgage", which a loan
  sets
- **THEN** the system rejects it and says the loan sets that rule

### Requirement: Removing a budget asks first
The Budgets page SHALL ask for confirmation in a dialog before removing a
rule that holds amounts, yearly amounts or bills, saying what will be
removed and that the fills and balance stay. A rule with nothing to remove
SHALL be removed without asking, with an Undo toast. A pot without a rule
SHALL offer no Remove rule action.

#### Scenario: Confirm the removal
- **WHEN** the user chooses Remove rule on "Groceries", which tops up to
  400.00 with 1 month amount
- **THEN** a dialog says the 400.00 amount and 1 month amount will be
  removed and its fills and balance stay, and nothing changes until the
  user confirms

#### Scenario: Unsaved edits don't change the dialog
- **WHEN** the user picks Yearly on "Groceries" without saving and then
  chooses Remove rule
- **THEN** the dialog still describes its 400.00 amount

#### Scenario: Nothing to list
- **WHEN** the user removes the rule of "Streaming", a Bills pot without
  bills
- **THEN** it becomes a pot without a rule without asking, and a toast
  offers Undo

#### Scenario: Nothing to remove
- **WHEN** the user opens "Gifts", which has no rule
- **THEN** its editor shows no Remove rule action

### Requirement: Remove a month's override
The system SHALL let the user remove a rule's own amount for one month, so
that month uses the rule's amount again, or has no proposal when there is
no amount. Other months SHALL be unchanged. The system SHALL reject removing
a month amount that does not exist.

#### Scenario: Back to the default
- **WHEN** "Groceries" tops up to 400.00 with 600.00 for December, and the
  user removes December's amount
- **THEN** December proposes up to 400.00, and the other months keep theirs

#### Scenario: No default to fall back to
- **WHEN** "Gifts" has no rule amount and 50.00 for December only, and the
  user removes December's amount
- **THEN** "Gifts" has no proposal in December

#### Scenario: No override that month
- **WHEN** the user tries to remove November's amount of "Groceries",
  which has none for November
- **THEN** the system rejects the request

## ADDED Requirements

### Requirement: One fill rule per pot
Every category SHALL be a pot with exactly one fill rule, or an Income
category (see the `envelopes` capability). The rules are Top up to, Add each
month, Yearly, By date (see the `yearly-budgets` capability), Save up to,
Bills (see the `bill-budgets` capability) and No rule. A new category SHALL
be a pot without a rule, or Income under an Income parent, or part of its
parent's pot under a covering parent. Tab groups and tabs SHALL have no pot.

#### Scenario: New categories are pots
- **WHEN** the user creates a top-level category "Groceries"
- **THEN** "Groceries" is a pot without a rule

#### Scenario: Make a category yearly
- **WHEN** the user gives "Clothing" a Yearly rule of 1200.00 a year
- **THEN** "Clothing" has a pot and Autofill spreads 1200.00 over the year

#### Scenario: Make a category bills
- **WHEN** the user switches "Streaming" to Bills
- **THEN** "Streaming" is a Bills pot, without bills until the user adds
  them

#### Scenario: No kind for a tab
- **WHEN** the user tries to give "Tabs / Jan" a Yearly rule
- **THEN** the system rejects the request

## REMOVED Requirements

### Requirement: One budget kind per category
**Reason**: A budget kind is now a pot's fill rule or Income, and every
category is a pot.
**Migration**: See "One fill rule per pot". The switch-over turns monthly
budgets into Top up to or Add each month.

### Requirement: A subcategory's limit is a cap inside its parent
**Reason**: Money sits in exactly one pot, so a limit inside a parent's
pot no longer means anything. A subcategory can't have a pot while its
parent has one.
**Migration**: The switch-over removes a subcategory's budget under a
parent with a budget and lists it. A user who wants a separate amount splits
the parent into subcategory pots.

### Requirement: Removing a parent's budget names its subcategories
**Reason**: A subcategory can't hold a pot while its parent has one, so
there is never a subcategory budget to name.
**Migration**: None. Removing a parent's rule keeps it covering; splitting
it shows each subcategory's balance first.
