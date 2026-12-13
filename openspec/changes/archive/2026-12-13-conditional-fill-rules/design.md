# Design

## Context

Fill rules are pure functions in `budgets/rules.py`. `proposal(rule,
month, carry, ...)` works from a `Rule` that `budgets/envelopes.py`
(`rules_for`) builds per pot and month from `CategoryLimit` amounts.

`liquidity-report` added reserves. Each reserve had:
- `Category.is_reserve`;
- its own goal (`reserve_goal_cents`);
- linked off-budget accounts (`ReserveAccount`);
- a total at a date.

It also added free and earmarked money. This change makes one rule's amount
depend on a reserve, and simplifies reserves into buffers after a UI/UX
review.

## Goals / Non-Goals

**Goals:**
- Model the household's rule: "spending money halves while the buffer is
  below its goal, until it is filled back up".
- Give a buffer one figure to watch: its balance against its rule's
  maximum.
- Use names that match how the household thinks: a buffer isn't free to
  spend.
- Keep `proposal()` pure and its existing table tests unchanged.
- Make it obvious on the Budgets page when, and why, a pot fills less.
- Have one Save in the rule editor, not a second form.

**Non-Goals:**
- A general condition language (To assign, buffer money, dates, other
  pots' balances).
- Conditions that raise an amount, or more than one per rule.
- Conditions on Bills, loans, Yearly or By date.
- One Save for the whole budget sheet, or a sticky sheet header. Both
  apply to every sheet and are left to their own issue.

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

Validation is done in the API:
- the kind is Top up to, Add each month or Save up to;
- the target is a buffer;
- the pot is not its own buffer;
- the percentage is from 0 to 99.

Changing the rule to another kind clears the condition. That is enforced
in `Category.save()`, so plan applies and other kind switches clear it
too.

### Buffers: the goal is the rule's maximum

The database keeps `is_reserve` as the buffer mark, so no rename is
needed. The user-facing name is "Buffer".

A buffer's goal is not stored. In a month it is:
- Save up to's maximum (`cap_cents` of the default in effect), or
- Top up to's amount for that month, a month's own amount included.

A buffer's total is its pot balance. Below its goal means the balance is
under the goal, and the amount below is the goal minus the balance.

A buffer's rule must have a maximum:
- Marking a pot without Save up to or Top up to as a buffer is rejected by
  the API. The sheet avoids that by switching the rule editor to Save up
  to: saving the rule, then the mark.
- Switching a buffer's rule to another kind, or removing its rule, is
  rejected with "Unmark it as a buffer first".

Alternatives considered:
- *A separate goal only when the rule has none.* This keeps two figures
  for the case that confused the household, so it was rejected.
- *Keeping linked accounts but hiding them.* An invisible figure would
  move the total, so it was rejected.

### Removing linked accounts and the separate goal

One migration does three things:
1. It unmarks reserves whose rule is neither Save up to nor Top up to, and
   clears the conditions that point at them.
2. It drops `reserve_goal_cents`.
3. It deletes the `ReserveAccount` model.

A reserve that keeps its mark gets its rule's maximum as its goal. That
goal may differ from the one it had before.

### Names: shown versus internal

The UI and MCP use the new names:
- Buffer;
- buffer money (To assign plus what buffers hold, minus waiting money);
- planned money (what the other pots hold above zero).

The REST API keeps `is_reserve`, `reserve`, `free_cents` and
`earmarked_cents`, so the frontend and tests change only where text is
shown.

MCP renames its keys and description:
- `reserve` becomes `buffer`;
- `free` becomes `buffer_money`;
- `earmarked` becomes `planned_money`.

MCP clients read those keys as words.

### Apply the reduction before `proposal()`

`rules_for(pots, month, start)` already resolves the month's amount. When
a pot has a condition and its buffer was below its goal at the end of the
month before, `rules_for` does three things:
- it sets `amount_cents = ceil(amount × percent / 100)`;
- it keeps the full amount in `full_cents`;
- it records `reduced_percent` and `reserve_id` on the `Rule`.

`proposal()` stays untouched. Save up to's `cap_cents` is not reduced, so
"keeps its maximum" follows from the existing formula.

The check date is the end of the month before, which matches the "carry"
convention. In the start month it is the day before the start. The
buffer's goal at that check is the month before's maximum. Totals are
worked out once per buffer, not once per pot.

### Losing the buffer

`SET_NULL` on the FK handles a deleted category. Unmarking a buffer, in
the same transaction, clears `condition_reserve` and `condition_percent`
on every pot that points at it. The sheet first fetches the dependents
(`GET /api/categories/<id>/reserve/` returns them) to show the dialog.

### The condition in the rule editor

BudgetEditor gets one optional line under the amount, shown only for Top
up to, Add each month and Save up to when another buffer exists:

"While [buffer ▾] is below its goal, fill [Half | A quarter | Nothing |
Custom…]"

Custom shows a percentage field. The line is sent with the rule's own
PUT (`condition` beside `kind` and the amounts), so the editor has one
Save. The separate condition form in PotSettings goes away.

The Buffer toggle in PotSettings behaves in one of two ways:
- On a pot with Save up to or Top up to, it saves the mark at once, like
  Counts as saving.
- On any other pot, it switches the rule editor to Save up to. Saving the
  rule then marks the pot.

### Captions and labels

- The caption is the rule only, always with the rule's full amount. A
  conditioned pot adds "halved", "paused" or "N%" with "while <buffer> is
  below goal".
- State goes into labels beside the name:
  - "Buffer" (neutral);
  - "€N below goal" (secondary/amber);
  - "Halved", "Paused" or "N%" (secondary/amber) while a condition holds.
- The sheet's proposal line carries the reduced amount: "Proposal for
  December: €200 (halved)".

### Needs a look

`_envelope_attention` gains "buffer low": for the current month, each
buffer whose dependents fill less, with how far it is below its goal and
the reduced pots. It is placed after buffer money falling. The Overview
and the Budgets page show it as "Emergency budget €3,000 below goal ·
Spending money halved" and open the buffer's sheet.

### Forecast and plans

The forecast's later months use the amount `rules_for` would give for
that month, with today's buffer state instead of the month before's. A
future month's balance can't be known, and "below today" is the best
guess at what the household will spend.

Year plans read amounts without the reduction. They call `YearBudget` on
the raw amounts and add the condition to the caption text.

### API shape

**Envelopes response.** The envelope pot's `rule` gains `condition:
{reserve_id, reserve_name, percent, holds, amount_cents}`, or null.
- `rule.amount_cents` stays the rule's own, full amount, because the
  budget sheet's editor shows and saves it.
- The condition's `amount_cents` is the reduced amount while it holds,
  and null otherwise.
- A pot's `reserve` becomes `{goal_cents, total_cents, below_cents}`, with
  no `accounts`.

**Rule PUT.** It accepts `condition` as `{reserve_id, percent}` or null. A
PUT with the pot's own kind, a condition and no amount changes only the
condition.

**MCP.** It passes the same objects through under its own key names.

### Backup

`FORMAT_VERSION` goes to 6 with a converter for older files:
- drop `budgets.reserveaccount` rows;
- drop `reserve_goal_cents`;
- unmark reserves whose rule has no maximum.

Conditions are FKs between categories and are remapped like `parent`.

## Risks / Trade-offs

- **[Lag of a month]** A buffer that drops on the 2nd halves spending only
  from the next month. This is deliberate: it matches how Top up to reads
  the month before, and it keeps a month's fills from moving under the
  user's feet. The caption and the Needs a look item make it explicit.
- **[Goals change for existing reserves]** A reserve with a separate goal
  above its rule's maximum (the demo: 20,000.00 against a 10,000.00
  maximum, with a bond) now has the maximum as its goal. Reserves have
  existed only since 11 December 2026, so few households are affected.
- **[A buffer kept in a bond]** A household that does count a bond toward
  its buffer can no longer model that. The household that asked for
  buffers keeps its bond outside the buffer.
- **[Renamed MCP keys]** Clients that read `free`, `earmarked` or `reserve`
  break. The keys shipped days ago, and the tool's description is the
  contract MCP clients read.

## Migration Plan

1. Add `condition_reserve` and `condition_percent` (done in the first
   migration of this change).
2. A second migration:
   - unmarks reserves without a maximum and clears conditions on them;
   - drops `reserve_goal_cents`;
   - deletes `ReserveAccount`.
3. Backup format 6 with its converter.

Rollback restores the fields, with the goals and links lost. That is
acceptable for a mark that is days old.
