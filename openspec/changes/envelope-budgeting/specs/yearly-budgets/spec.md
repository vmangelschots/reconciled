# Spec Delta

## MODIFIED Requirements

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
  subcategory "Instalments", which has no pot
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

## ADDED Requirements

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
  subcategory "Flights", which has no pot
- **THEN** "Holidays" shows 800.00 spent

## REMOVED Requirements

### Requirement: Yearly budget
**Reason**: A yearly amount no longer resets each year. It is a fill rule
for a pot that keeps what is left.
**Migration**: See "Yearly rule". Existing yearly budgets keep their amounts
and history as Yearly rules.

### Requirement: Budgeting start month
**Reason**: The start month now starts envelopes as a whole, not only
yearly budgets.
**Migration**: See "The start month" in the `envelopes` capability. An
existing start month is cleared by the switch-over, which asks for one.

### Requirement: Start month on the Budgets page
**Reason**: The start month is shown and moved as part of envelopes.
**Migration**: See "The start month" in the `envelopes` capability.

### Requirement: A target in the start year
**Reason**: A By date rule always saves towards its next due date from the
month it is viewed in, so the start year needs no rule of its own.
**Migration**: None. A due date before the start month is saved towards
next year's due date.

### Requirement: Yearly runway and pace
**Reason**: A pot holds the money that is there, so its Available replaces
the runway. A pace has no meaning once money from earlier months and years
can be in the pot.
**Migration**: The pot's Available and Autofill's proposal show what is
left and what is still to fill.

### Requirement: Yearly budget ahead of pace
**Reason**: There is no pace for pots. Running out shows as a negative pot.
**Migration**: Negative pots are listed in Needs attention (see the
`overview` capability).

### Requirement: Target paid within tolerance
**Reason**: A By date pot is paid out of its balance. What it lacks or has
over shows in its balance, so there is no tolerance to judge.
**Migration**: None.

### Requirement: Target states
**Reason**: Replaced by the pot's balance and next due date. A By date pot
still short close to its due date is listed in Needs attention.
**Migration**: See "By date pots still short" in the `overview` capability.
