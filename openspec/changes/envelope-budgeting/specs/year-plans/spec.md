# Spec Delta

## MODIFIED Requirements

### Requirement: What a draft can change
A draft SHALL let the user change everything the rule editor can for a
category: its rule, amount, Save up to maximum, due date, bills, month
amounts, giving it a rule and removing it. A loan category SHALL be locked
to its loans in a draft as in the real budget. Tabs SHALL NOT be listed.
A draft SHALL follow the rule that a parent and its subcategories don't
both have a rule.

#### Scenario: Remove a budget in a draft
- **WHEN** in draft "Lean" the user removes the rule of "Hobbies"
- **THEN** the draft lists "Hobbies" without a rule, and the real budget
  keeps it

#### Scenario: A loan in a draft
- **WHEN** the user opens "House A" in a draft
- **THEN** it shows its installments as locked, with a link to the loan's
  schedule, and no editor

#### Scenario: Save up to in a draft
- **WHEN** in draft "2027 plan" the user gives "Electricity" Save up to
  300.00 a month with a maximum of 1,600.00
- **THEN** the draft saves it, and the real budget is unchanged

### Requirement: A budget's year total
A row's plan for the year SHALL be its planned fills: for Top up to, Add
each month and Save up to, the sum of its twelve months, each its own amount
or else the rule's; for Bills, the bills that count in each month; for a
loan category, its installments dated in the year; for Yearly, its amount,
pro-rated in the start month's year; for By date, its amount. A pot without
a rule SHALL have no plan.

#### Scenario: Monthly with a December exception
- **WHEN** "Groceries" tops up to 600.00 a month with 800.00 for December
- **THEN** its year plan is 7,400.00, shown with 600 a month

#### Scenario: A bill ending in March
- **WHEN** a Bills pot has 40.00 that ends in March and 15.00 all year
- **THEN** its year plan is 3 x 40.00 + 12 x 15.00 = 300.00

#### Scenario: Saving for electricity
- **WHEN** "Electricity" saves 300.00 a month up to 1,600.00
- **THEN** its year plan is 3,600.00, since the pot is paid out each year
  and saved up again

### Requirement: Year totals
The headline SHALL lead with what's left to assign for the year and its
share of income, with a bar splitting income into planned fills and left
to assign, and a line with planned fills and their actual figure. Planned
fills SHALL count every pot once.

#### Scenario: Left to save
- **WHEN** income is 42,600.00 and planned fills 38,900.00
- **THEN** the headline shows "€3,700 left to assign · 9% of €42,600
  income"

#### Scenario: Caps aren't counted twice
- **WHEN** "Food" plans 9,600.00 and covers its subcategories
- **THEN** planned fills count 9,600.00 for them

#### Scenario: Over income
- **WHEN** planned fills are 44,000.00 and income 42,600.00
- **THEN** the headline shows "€1,400 short" and the bar's excess is in the
  critical colour

### Requirement: A plan without income or budgets
Without income lines, the headline SHALL show the year's planned fills and
"Add income to see what's left to assign", leading to the suggestions. With
no rules and no income lines either, the Year view SHALL say so and link to
the month view to give a first category a rule.

#### Scenario: First visit to 2027
- **WHEN** 2027 has pots with planned fills of 38,900.00 and no income
  lines
- **THEN** the headline shows "€38,900 planned fills" and "Add income to
  see what's left to assign", not a negative amount

#### Scenario: Nothing yet
- **WHEN** no pot has a rule and there are no income lines
- **THEN** the Year view says there is nothing to plan yet, with a link to
  the month view

### Requirement: Actual figures
Each row and total SHALL show an Actual figure: for a future year, over
the last 12 complete months, with the column header naming them; for the
current year, so far this year; for a past year, the whole year. Spending
SHALL be counted as in the month view, income as the line category's net
inflow. For the current and past years, each pot's row SHALL also show
what was actually filled.

#### Scenario: Planning 2027 in November
- **WHEN** on 16 November 2026 the user opens a 2027 plan
- **THEN** the Actual column's header reads "Last 12 mo (Nov–Oct)"

#### Scenario: An income line without a category
- **WHEN** "Gift from parents" has no category
- **THEN** its Actual shows a dash

#### Scenario: Filled and spent
- **WHEN** on 14 June 2027 "Clothing" plans 1,200.00, was filled 500.00 and
  spent 650.00 so far
- **THEN** its row shows 1,200.00 planned, 500.00 filled and 650.00 actual
