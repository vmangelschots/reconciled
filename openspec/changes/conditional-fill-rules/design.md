# Design

## Context

Fill rules are pure functions in `budgets/rules.py`. `proposal(rule,
month, carry, ...)` works from a `Rule` that `budgets/envelopes.py`
(`rules_for`) builds per pot and month from `CategoryLimit` amounts.
`liquidity-report` adds reserves: `Category.is_reserve`, a goal, linked
accounts, and a reserve's total at a date. This change makes one rule's
amount depend on that total.

## Goals / Non-Goals

**Goals:**
- Model the household's rule: "spending money halves while the buffer is
  below its goal, until it is filled back up".
- Keep `proposal()` pure and its existing table tests unchanged.
- Make it obvious on the Budgets page when, and why, a pot fills less.

**Non-Goals:**
- A general condition language (To assign, free money, dates, other
  pots' balances).
- Conditions that raise an amount, or more than one per rule.
- Conditions on Bills, loans, Yearly or By date.

## Decisions

### Store the condition on the category

`Category` gains:
- `condition_reserve`: a FK to `Category`, nullable, `on_delete=SET_NULL`;
- `condition_percent`: a small int from 0 to 99, nullable.

Both are set or both are null. The condition is the pot's, not a month's:
a month's own amount in `CategoryLimit` is reduced the same way.

Alternative: a field on `CategoryLimit`. It was rejected because limits
are per from-month rows, and a condition that changed with the default
history would be surprising.

Validation is done in the serializer and API:
- the kind is Top up to, Add each month or Save up to;
- the reserve has `is_reserve`;
- the pot is not its own reserve;
- the percentage is from 0 to 99.

Changing the rule to another kind clears the condition.

### Apply the reduction before `proposal()`

`rules_for(pots, month, start)` already resolves the month's amount. When
a pot has a condition and the reserve was below its goal at the end of
the month before, it sets `amount_cents = ceil(amount × percent / 100)`
and records `reduced_percent` and `reserve_id` on the `Rule`.
`proposal()` stays untouched. Save up to's `cap_cents` is not reduced, so
"keeps its maximum" follows from the existing formula. Captions use
`reduced_percent`.

The check date is the end of the month before, which matches the
"carry" convention. In the start month it is the day before the start.
The reserve's total comes from `liquidity-report`'s reserve total at a
date. For a whole month table, the totals are computed once per reserve,
not once per pot.

### Losing the reserve

`SET_NULL` on the FK handles a deleted category. Unmarking a reserve, in
the same transaction, clears `condition_reserve` and `condition_percent`
on every pot that points at it. The sheet first fetches the dependents
(`GET /api/categories/<id>/reserve/` returns them) to show the dialog.

### Forecast and plans

The forecast's later months use the amount `rules_for` would give for
that month, with today's reserve state instead of the month before's. A
future month's reserve total can't be known, and "below today" is the
best guess at what the household will spend.

Year plans read amounts without the reduction. They call `YearBudget` on
the raw amounts and add the condition to the caption text.

### API shape

The envelope pot's `rule` gains `condition: {reserve_id, reserve_name,
percent, holds, amount_cents}` or null. `rule.amount_cents` stays the
rule's own, full amount, because the budget sheet's editor shows and saves
it; the condition's `amount_cents` is the reduced amount while it holds
(null otherwise), and the caption shows that one. The rule PUT accepts `condition` as
`{reserve_id, percent}` or null. A PUT with the pot's own kind, a
condition and no amount changes only the condition. MCP passes the same object through.

## Risks / Trade-offs

- **[Lag of a month]** A buffer that drops on the 2nd halves spending only
  from the next month. This was chosen deliberately: it matches how Top up
  to reads the month before, and it keeps a month's fills from moving
  under the user's feet. The caption makes it explicit.
- **[Bond values update by hand]** The reserve's total uses the last set
  value of a linked account. A stale bond value can keep a condition from
  holding, or make it hold. The reserve's row shows its total, so it can be
  checked.
- **[Depends on liquidity-report]** This change can't be applied before
  it. The branch is stacked on `change/liquidity-report`.

## Migration Plan

One migration adds the two nullable fields. Nothing is set, so all
proposals stay the same. Backup gains the fields, and older backups
restore without them. Rollback is dropping the fields.

## Open Questions

- Should the household's rule look at the liquid part only (10,000.00) or
  at the total with the bond (20,000.00)? This design uses the reserve's
  goal and total. The household can set the goal to 10,000.00 and leave
  the bond unlinked if they mean the liquid part.
