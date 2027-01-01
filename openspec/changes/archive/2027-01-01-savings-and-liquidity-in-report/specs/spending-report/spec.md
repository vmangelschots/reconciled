# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Net and savings rate`
- TO: `### Requirement: Net and saved`

## MODIFIED Requirements

### Requirement: Profit and loss table
The Reports page SHALL show a table with an Income section, then an
Expenses section: a row per category, largest total first, uncategorized
last, a column per month, then Total and Avg, and a Total income or Total
expenses row closing each. A section without rows SHALL be left out.
Amounts SHALL be whole euros, a zero a muted dash, and a negative a minus
amount in the normal text colour.

#### Scenario: Totals add up
- **WHEN** "Groceries" spent 412.00 in September and 388.00 in October in
  a two-month period
- **THEN** its Total is €800, and Total expenses sums each column

#### Scenario: Both sections
- **WHEN** the period has salary and spending
- **THEN** the table lists Income with Total income, then Expenses with
  Total expenses, then Net, Saved and Liquidity

### Requirement: Net and saved
Closing the table the page SHALL show per month, and in Total and Avg: Net
(Total income minus Total expenses), Into saving (the saving share of money
out, see dashboard) and Saved (Net plus Into saving). Into saving SHALL be
left out when the period has none. With Saved the page SHALL show the savings
rate: Saved as a share of Total income. The rate SHALL be left out when Total
income isn't positive, and in the Avg column.

#### Scenario: A month's figures
- **WHEN** a month has 2,900.00 of salary, and 2,000.00 of "Home" with a
  100.00 refund, and nothing into saving
- **THEN** Total expenses is 1,900.00, Total income 2,900.00, Net 1,000.00
  and Saved 1,000.00 with 34%, and there is no Into saving row

#### Scenario: Pension and the mortgage
- **WHEN** a month has 4,000.00 income and 3,100.00 expenses, including
  150.00 in "Pension", which counts as saving, and a matched mortgage payment
  with 450.00 principal
- **THEN** Net is 900.00, Into saving 600.00 and Saved 1,500.00 with 38%, and
  Total expenses is still 3,100.00

#### Scenario: Saving more than what was left
- **WHEN** a month has 3,000.00 income and 3,200.00 expenses, of which 600.00
  into saving
- **THEN** Net is -200.00 and Saved 400.00 with 13%

#### Scenario: An unmatched mortgage payment
- **WHEN** a mortgage payment isn't matched to its installment
- **THEN** none of it is in Into saving or Saved until it is matched

#### Scenario: No income
- **WHEN** a month has no income and 500.00 expenses
- **THEN** Saved shows -500.00 without a rate

### Requirement: Period summary
Under its title the page SHALL state the period and what it covers, then
a line with the period's spending, income, savings rate and liquidity change.
The savings rate SHALL be left out without one, and so SHALL the liquidity
change.

#### Scenario: Summary line
- **WHEN** the period spent 21,400.00 of 26,100.00 income, with nothing into
  saving, and liquid money rose 3,900.00
- **THEN** the page says "Spent €21,400 · Income €26,100 · Saved 18% ·
  Liquidity +€3,900"

### Requirement: Transactions behind a figure
Selecting a non-zero month cell of a category row, or a chart segment,
SHALL open a sheet of the rows behind it: the figure's own direction
largest first, then the opposite one. Money in SHALL show a "+" in the
positive colour. Its header SHALL show the category, month, figure, count
and accounts. The rows SHALL add up to the figure. A split SHALL list only
the counted part and its full amount.

#### Scenario: A parent's cell
- **WHEN** the user selects "Groceries" for September
- **THEN** the sheet lists the rows in "Groceries" and its subcategories,
  across all accounts, adding up to the cell

#### Scenario: A part of a split
- **WHEN** a -60.00 transaction has a -40.00 part in "Groceries"
- **THEN** the sheet lists -40.00 and says it is part of 60.00

#### Scenario: Other in the chart
- **WHEN** the user selects the Other segment
- **THEN** it isolates Other, and no sheet opens

#### Scenario: An income cell
- **WHEN** the user selects "Income" for September
- **THEN** the sheet lists the money in, largest first, adding up to the
  cell

#### Scenario: Cells that open nothing
- **WHEN** the user selects a zero cell, a Total or Avg cell, or a cell of
  a total, Net, Into saving, Saved or Liquidity row
- **THEN** no sheet opens

#### Scenario: Touch on the chart
- **WHEN** the user taps a segment below 1024px
- **THEN** the tooltip shows, no sheet opens, and table cells still open it

#### Scenario: Sheet loading and errors
- **WHEN** the sheet's rows are loading, or fail to load
- **THEN** the sheet shows a placeholder, or an error with a notification,
  and the report behind it stays as it was

## ADDED Requirements

### Requirement: Liquidity in the table
The table's last row SHALL be Liquidity: how much the Everyday and Savings
accounts together went up or down in each month, as Liquid in the Liquidity
view, signed, up to today for the current month. A month without a month end
before it SHALL show a dash. Total SHALL add up the months that have a
figure.

#### Scenario: Money moved to investments
- **WHEN** a month has Net 900.00 and a 200.00 transfer from "Checking" to an
  investment account
- **THEN** Liquidity shows +€700, while Net and Saved don't change

#### Scenario: Money moved to savings
- **WHEN** 300.00 goes from "Checking" to a savings account
- **THEN** Liquidity doesn't change

#### Scenario: The same as the Liquidity view
- **WHEN** the Liquidity view shows "Liquid -€1,200.00" for March
- **THEN** March's Liquidity shows -€1,200

#### Scenario: The first month
- **WHEN** the period starts with the month of the first transaction
- **THEN** that month's Liquidity shows a dash, and Total counts the months
  after it
