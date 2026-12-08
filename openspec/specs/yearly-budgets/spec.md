# yearly-budgets Specification

## Purpose
Yearly budgets let a category have an allowance per calendar year, or one
payment due on a date each year, instead of a monthly limit, and track
what has been spent against it since budgeting started.

## Requirements

### Requirement: Yearly budget on a date
A pot with a By date rule SHALL have an amount and a due date, given as a
day and a month, that apply every year. The system SHALL reject 29 February
as a due date. The pot's row SHALL show the next due date.

#### Scenario: Set a target
- **WHEN** the user gives "Property tax" a By date rule of 400.00 due on
  1 November
- **THEN** "Property tax" is saved up to 400.00 by 1 November of every year

#### Scenario: Reject 29 February
- **WHEN** the user sets a due date of 29 February
- **THEN** the system rejects it

#### Scenario: A subcategory's spending pays the target
- **WHEN** "Property tax" has a By date pot and 400.00 is spent in its
  subcategory "Instalments", which it covers
- **THEN** the 400.00 comes out of "Property tax"'s pot

### Requirement: Start year is pro-rated
In the start month's year, a Yearly rule's amount SHALL be its amount times
the months from the start month through December, the start month included,
divided by 12 and rounded down to the cent. Later years SHALL use the full
amount. When an amount is pro-rated, its full amount and the start month
SHALL be shown with it.

#### Scenario: Starting in October
- **WHEN** the start month is October 2026 and "Clothing" has 1200.00 a
  year
- **THEN** "Clothing" has 300.00 to fill in 2026, shown as "of 1,200 · from
  Oct", and 1200.00 in 2027

#### Scenario: Starting in June
- **WHEN** the start month is June 2027 and "Gifts" has 1200.00 a year
- **THEN** "Gifts" has 700.00 to fill in 2027, 100.00 a month

#### Scenario: Rounded down to the cent
- **WHEN** the start month is November 2026 and "Gifts" has 1000.00 a
  year
- **THEN** "Gifts" has 166.66 to fill in 2026

#### Scenario: Before the start year
- **WHEN** the start month is October 2026 and the user views a month in
  2025
- **THEN** no pots are shown for 2025

### Requirement: Editing a yearly amount
Changing a yearly budget's amount, or a target's amount or due date,
SHALL apply to the current calendar year and every later year. Earlier
years SHALL keep the values they had. The change SHALL apply to the
whole current year, not only the months after it. The editor SHALL say
which years the change applies to.

#### Scenario: Raise next year's budget
- **WHEN** "Clothing" was 1200.00 in 2026 and the user changes it to
  1500.00 in January 2027
- **THEN** 2027 uses 1500.00, and viewing December 2026 still shows
  2026's 1200.00 (300.00 from October)

#### Scenario: A change mid-year covers the whole year
- **WHEN** the user changes "Clothing" from 1200.00 to 1500.00 in June
  2027
- **THEN** all of 2027 uses 1500.00

#### Scenario: Moving a due date
- **WHEN** "Property tax" was due on 1 November in 2026 and the user
  moves it to 15 October in 2027
- **THEN** 2027 expects it on 15 October, and 2026 still expected it on
  1 November

#### Scenario: The editor states the scope
- **WHEN** on 5 January 2027 the user edits "Clothing" while viewing
  December 2026
- **THEN** the editor says the change applies to 2027 and later and that
  2026 stays 1200.00

### Requirement: Switching between yearly kinds keeps the budget
Switching a category between yearly and yearly on a date SHALL keep its
amount and its history. Switching to yearly on a date SHALL require a
due date. Switching to yearly SHALL drop the due date from the current
year on; earlier years keep theirs.

#### Scenario: Yearly to on a date
- **WHEN** "Property tax" is yearly with 400.00 since 2026 and the user
  switches it to yearly on a date, due 1 November, in 2027
- **THEN** it keeps 400.00 and its history, without asking for
  confirmation

#### Scenario: A due date is required
- **WHEN** the user switches "Property tax" to yearly on a date without
  a due date
- **THEN** the system rejects it

### Requirement: Amount history
The category settings SHALL show a yearly budget's history, read-only:
one line per year in which its values changed, newest first. Each line
SHALL show the amount, plus the due date for a target. The newest line
reads as applying from its year onward. More than one change in the same
year SHALL show as one line with the last values.

#### Scenario: Two years of history
- **WHEN** "Clothing" was set to 1200.00 in 2026 and changed to 1500.00
  in 2027
- **THEN** its history shows "2027 onward 1500.00" and "2026 1200.00"

#### Scenario: Several changes in one year
- **WHEN** the user changes "Clothing" to 1300.00 and then to 1500.00,
  both in 2027
- **THEN** the history shows one line for 2027 with 1500.00

#### Scenario: A single line is not a history
- **WHEN** "Clothing" has only been set in 2026
- **THEN** the category settings show its current amount without a
  history to open

### Requirement: Yearly rule
A pot with a Yearly rule SHALL have one amount per calendar year, which
Autofill spreads over the year (see the `fill-rules` capability). The pot's
spending, including that of its subcategories, SHALL come out of its
balance whatever the month. Money not spent SHALL stay in the pot, also
into the next year.

#### Scenario: Spending in any month counts
- **WHEN** "Clothing" is 1200.00 a year, was filled 100.00 a month from
  January and spent 300.00 in February and 500.00 in June
- **THEN** at the end of June "Clothing" has 600.00 filled, 800.00 spent and
  -200.00 available

#### Scenario: A new year keeps what is left
- **WHEN** "Clothing" had 400.00 available at the end of 2027 and is 1200.00
  a year
- **THEN** in January 2028 it starts with 400.00 available and Autofill
  proposes 100.00

#### Scenario: Subcategories count against a yearly parent
- **WHEN** "Holidays" is Yearly and spent 300.00 directly and 500.00 in its
  subcategory "Flights", which it covers
- **THEN** "Holidays" shows 800.00 spent
