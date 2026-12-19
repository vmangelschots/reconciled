# Design

## Context

`seed_demo` builds the household in one function with inline `create` calls
(see proposal.md - Why). The daily reset wipes every household and runs the
seed in one transaction, and `seed_demo --if-empty` runs in the backend's init
container, so the seed must stay fast (well under a second of real work) and
must not call external services. The data was modelled on the shape of a real
household on the production instance: its category tree, which pots use which
rule, typical monthly amounts and how often each kind of payment happens. No
name, payee, amount or account from it is copied.

## Goals / Non-Goals

**Goals:**
- Data that reads as one believable family's finances across every page.
- Every feature with a page or a panel has a row to show.
- Readable seed code: the household described as data tables, a small amount
  of code that turns them into rows.

**Non-Goals:**
- Simulating a full year or more of history (four months is enough for
  Reports and keeps the reset fast).
- Seeding portfolio imports, value adjustments on investments, year plans or
  access tokens.

## Decisions

### The household

The Janssens–De Smet family (fictional): two working parents and two
children, living in a terraced house with a mortgage.

| Account | Type | Role |
|---|---|---|
| Gezamenlijke rekening | checking | salaries in, bills and mortgage out |
| Dagelijkse rekening | checking | groceries and daily spending, topped up from the joint account |
| Spaarrekening | savings | monthly saving, the emergency money |
| Visa | credit card | online shopping and travel, paid off monthly from the joint account |
| Pensioensparen | investment | yearly pension savings payment |
| Woning | property | the house |
| Hypotheek | loan | mortgage on the house, paid on the 2nd from the joint account |

Category tree (rule in brackets, amounts per month unless noted):

- **Income** (income): Salary, Child benefit
- **Food**: Groceries (Top up to €850), Takeaway (Top up to €150),
  Restaurant (Yearly €600)
- **Home & household**: Energy (Bills: one monthly advance), Water (Yearly
  €480), Internet & mobile (Bills), Household goods (no rule), Cat (Yearly €300)
- **Housing**: Mortgage (the loan's payment category), Property tax (By date,
  due in the autumn), Bank fees (Bills)
- **Insurance**: Home insurance, Hospitalisation insurance (Bills), Car
  insurance (By date, due once a year)
- **Healthcare** (Top up to €120, covering its subcategories): Doctor, Pharmacy,
  Dentist
- **Transport**: Fuel & charging (no rule), Car maintenance (Add each month €50,
  the pot that goes below zero after a garage bill this month), Public
  transport (no rule)
- **Kids**: School costs (Top up to €60), Pocket money (Top up to €20),
  Sports club (Yearly €450)
- **Clothing** (Yearly €1,200, covering its subcategories): Clothing kids,
  Clothing adults
- **Leisure**: Streaming (Bills: three services), Hobbies (no rule), Holidays
  (Yearly €2,500, a booking paid before the start month)
- **Savings**: Emergency budget (Save up to €400 up to €8,000, a buffer),
  Pension savings (Add each month €80, counts as saving), Spending money (Top
  up to €300, halved while the emergency budget is below its goal), Next car
  (Save up to €300 up to €12,000)
- **Gifts** (no rule)
- **Home** (groups pots without a rule): Garden, Furniture
- **Tabs** (tab group): Neighbours (money lent, partly repaid), Work expenses
  (an advance reimbursed by the employer)

The existing spec cases map onto this tree: Top up to (Groceries), Add each
month (Car maintenance, below zero), Yearly (Holidays), By date (Car insurance),
Save up to with buffer and condition (Emergency budget, Spending money), pots
without a rule under a grouping parent (Home: Garden, Furniture), Income
(Salary).

### Transactions from recurring templates plus one-offs

The seed describes payments as two tables:

- *Recurring*: payee, category, account, day of month (or weekdays for
  groceries), base amount and a spread. For each month from four months back
  to the current one, it creates the row if its date is not after today.
- *One-offs*: months back, day, payee, category, amount - the garage bill, a
  birthday present, a dentist visit, the holiday booking, a furniture buy.

Amounts take the base plus a deterministic variation (see below), rounded to
cents, so groceries land between e.g. €38 and €96 at Colruyt, Delhaize, Aldi
and Lidl. Bills keep their exact amount so they match their bill.

*Alternative:* hand-writing every transaction. Rejected: hundreds of lines
of data that would need editing whenever the layout of a month changes.

### Deterministic variation

A `random.Random` with a fixed seed string drives the spread and the choice of
shop. The variation depends on the month offset (months back), not the
calendar date, so a reset on the same day reproduces the household exactly,
and tests can assert on structure without hard-coding cents.

*Alternative:* `hash()`-based jitter. Rejected: Python's string hashing is
salted per process.

### Use the app's own services for linked rows

Transfers use `transfers.link_pair` on the two bank lines, the split uses
`splits.save_split`, the loan uses `loans.set_up_loan` with a setup date four
months back and then `sync_loan` for today, after the payments exist. This
keeps the seed honest: if a rule about transfers, splits or loan matching
changes, the seed follows it instead of writing fields by hand into a state
the app could never produce.

### Money that is already set aside

Salaries and starting balances would otherwise leave five figures in To
assign. The emergency budget gets €6,400 by hand in the start month (still
below its €8,000 goal, so Spending money stays halved), and Next car takes a
monthly share, so To assign stays a believable few thousand.

### Review items

The last few days get three rows: one with a history guess
(`category_confirmed=False`, source history, the category a past row of the
same payee had), one without a category from an unfamiliar shop, and one
incoming payment that is really a transfer waiting to be marked.

### Keeping exactly one pot below zero

Spending per pot is kept below what its rule fills over the seeded months;
the yearly and no-rule pots are either covered by Fill all or spend less than
they have received. The test asserts the below-zero list is exactly Car
maintenance, so a data tweak that pushes another pot under zero fails CI.

## Risks / Trade-offs

- [Month-length and early-in-month runs: on the 1st there is almost no current
  month data] → Recurring rows are skipped only when after today; the previous
  four full months always exist, and the below-zero garage bill is dated
  `min(2, today.day)` like today's Dentist row.
- [A future change to fill rules changes which pots end below zero] → The
  test names the expected below-zero pot, so the seed gets updated in the same
  change.
- [Longer seed makes the init container slower] → A few hundred rows in one
  transaction; measured in the test run, expected well under a second.
- [Real-looking chain names] → Only national chains and services; no local
  businesses, people or employers.

## Migration Plan

No migration. After merge, the demo environment's `update.sh` rolls out the
new image; the next 04:00 UTC reset (or a manual `reset-demo` job) replaces the
household. Rollback is the previous image plus a reset.
