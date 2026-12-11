# Design

## Context

Envelopes (archived change `2026-12-08-envelope-budgeting`) know which part
of the budget money is in pots. Some pieces already exist:

- Net worth per tier at each month end: `reports/balances.py`,
  `month_end_balances`.
- Pot balances at a month end: `budgets/envelopes.py`, `balances_at`.
- To assign and waiting: `to_assign_at` and `waiting`.
- A year plan's per-month planned fills and income: `budgets/plans.py`,
  `YearBudget` and `income_plan_cents`.
- Money in and out per month: `reports/report.py`.

What is missing is a notion of a reserve, a definition of free money, the
saving share of money out (#55), and a page that puts these together.

The household's case drives the design. Their buffer has a 20,000.00 goal.
It is 10,000.00 in a savings pot plus a 10,000.00 one-year bond in an
investment account, outside the budget.

## Goals / Non-Goals

**Goals:**
- Tell "a pot pays out what it saved for" apart from "free money slides".
- Show where net worth growth comes from, including saving that looks like
  spending (pension, mortgage principal).
- Warn early when the plan takes more than the income brings in.
- Give reserves a goal and a total that can include off-budget accounts.
  `conditional-fill-rules` will read that total.

**Non-Goals:**
- Conditional fill rules (the separate change).
- Projecting free money with the cash-flow forecast.
- Special handling of bond maturity.
- Investment returns versus contributions. #55 mentions it as an option
  for later.

## Decisions

### Reserve is a flag on the pot, not a new rule

A reserve keeps whatever rule fills it (usually Save up to). We add three
things to `Category`:

- `is_reserve` (bool);
- `reserve_goal_cents` (nullable, required when `is_reserve`);
- a `ReserveAccount` link table (`category`, `account` unique).

This was chosen over a new "Reserve" rule kind. A reserve still needs a
fill rule, and one rule per pot is a fill-rules invariant. A JSON list of
account ids on the category was also rejected: the link table keeps the
foreign keys, so backup's id remapping and archiving cleanup work through
the ORM.

Constraints are checked in the serializer:
- not Income;
- not a subcategory inside a covering parent;
- linked accounts are active and not in the Everyday or Savings tiers;
- an account belongs to one reserve at most.

### Free money formula

`free = budget_money(at) − Σ max(0, balance) over non-reserve pots − waiting(at)`
`earmarked = Σ max(0, balance) over non-reserve pots`

A pot below zero lowers free money because it is not in earmarked money:
overspending eats free money. Reserve pots are free whether they are above
or below zero.

Two moments use this formula:
- At a month end it uses `balances_at` and is the same as `to_assign_at`.
- For "today" it uses `to_assign`'s view, where later fills already count.

The Liquidity view uses month ends, and the current month uses today.

Alternative: free = To assign + reserves. This is the same number when no
pot is below zero. The chosen formula makes a pot below zero lower free
money explicitly, so the shortfall is visible in the trend.

### Saving share

`Category.counts_as_saving` (bool, default False). Per month the saving
share is the sum of two things:

1. Money out on categories that count as saving. This uses
   `counted_transactions` and goes through split parts like money out.
2. The principal of matched installments, paid from loans' payment
   categories. It is the change of the scheduled value adjustment linked to
   each matched payment in that month: the adjustment's new value minus the
   loan's value before it. This is already the "Post the principal on a
   match" adjustment, and no new bookkeeping is needed.

A loan's payment category is not given the flag. Its principal comes from
(2), so interest is never counted as saving.

### Net worth sources

These are the per-tier deltas of `month_end_balances` between consecutive
month ends. Liquid is Everyday plus Savings. The tier deltas add up to the
net worth change by construction. "Into saving" is shown next to them as a
separate figure, not as one of the parts. Pension money out lowers Liquid,
and the portfolio import raises Investments, so adding it would count it
twice.

### Plan against income

The plan is the current year's plan ("Current"), never a draft, as
"Drafts never feed other pages" requires.
- Income per month: `income_plan_cents(line, [m])` summed over the lines.
- Planned fills per month: the per-month amounts that `YearBudget` already
  computes for the year totals, counting every pot once.

Heading to year end:

```
free today + this month's remaining (income planned − income received)
           − this month's remaining (fills planned − fills made)
           + Σ months after this one (income − fills)
```

For the current month this is clamped to zero, so an over-filled or
over-received month doesn't add phantom money.

### API

`GET /api/reports/liquidity/?start=YYYY-MM&end=YYYY-MM` returns:
- `net_worth`: per month, `total_cents`, `change_cents`, `tiers` deltas and
  `saving_cents`;
- `free`: per month end from the start month, `budget_cents`,
  `earmarked_cents`, `free_cents` and `waiting_cents`, plus `reserves`;
- `plan`: the current year's months with `income_cents`, `fills_cents` and
  `heading_cents`, or `has_income: false`.

Before envelopes `free` and `plan` are null. Money in/out gains
`saving_cents` per month. The envelopes response gains `free_cents`,
`earmarked_cents` and per pot `reserve`: `{goal_cents, total_cents,
below_cents, accounts}`, or null.

### Attention

`_envelope_attention` adds "free money falling": four month ends from the
start month on, each of the last three lower than the one before. It is
placed after the lasting shortfall.

## Risks / Trade-offs

- **[Account values lag]** A bond's value only changes when the user sets
  it (value adjustments), so the reserve total uses the last value. That is
  acceptable; it is what net worth shows too.
- **[Free money at month ends costs queries]** Each month end runs
  `balances_at`. For a 12-month period that is 12 aggregate passes. Reuse
  one fills and outflow query grouped by month, as `month_end_balances`
  does for accounts.
- **[Principal from adjustments]** If a correction resets the loan, its
  adjustment is not an installment's and is not counted. That is right: a
  correction is not money paid.
- **[Three months is a guess]** "Free money falling" uses three month ends.
  It is easy to change later; the spec fixes it at three.

## Migration Plan

One migration adds `is_reserve`, `reserve_goal_cents`, `counts_as_saving`
and `ReserveAccount`, with defaults off and no data change. Backup gains
the fields. Older backups restore with the defaults. Rollback is dropping
the fields, since nothing else depends on them until
`conditional-fill-rules`.

## Open Questions

- Should the Overview Balance tile show free money? It is left out for now;
  the Liquidity view and Needs attention cover it.
