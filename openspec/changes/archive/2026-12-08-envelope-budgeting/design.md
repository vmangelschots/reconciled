# Design

## Context

See proposal.md for why. Today's budget figures come from limits:
`budgets/summary.py` (`monthly_limits`, `budget_rows`, `budget_totals`),
`yearly.py` (yearly rows, pace, target states) and `attention.py`. These are
combined by `month.py` (`month_budget`), which feeds the Budgets page and the
MCP `get_budget` tool. `reports/overview.py` builds the Overview tile from
the same rows, and `forecasting/forecast.py` reads `monthly_limits` and the
yearly rows. Rule amounts already have the storage they need:
`CategoryLimit`, with default history and month overrides, `YearlyBudget`,
`Bill`, loan lines from `loan_bills.py`, and plans in `plans.py` and
`apply.py`. Nothing stores money set aside.

Several households share one instance in shared tables, all scoped by
`HouseholdScoped` and `HouseholdOwned`, so the model switch applies to every
household at once.

## Goals / Non-Goals

**Goals:**
- One calculation for a month's envelopes, shared by Budgets, the Overview
  and MCP, as `month_budget` is today.
- Store only what the user decides: fills and rules. Work out balances, To
  assign and the shortfall from fills and transactions, so they can never
  drift.
- Reuse the existing rule storage (limits with history, yearly amounts,
  bills, loans, plans) instead of new rule tables.

**Non-Goals:**
- Snapshots or caching of balances. The households are small, and aggregate
  queries per request are enough.
- Keeping limit-based budgeting as an option next to envelopes.
- The liquidity report and conditional rules (see proposal.md, out of
  scope).

## Decisions

### 1. Fills are the only new data: `PotFill(category, month, amount_cents)`

One row per pot per month, unique on (category, month). A missing row means
0. Setting a fill writes the row, and setting it to 0 deletes it. Move,
Autofill and Fill all are only ways of writing fills, each in one
`transaction.atomic()`. Fill all returns the previous values of the fills it
changed. Undo sends them back through a batch endpoint, so the server keeps
no undo state.

*Alternatives:* an assignment ledger, one row per action, would keep the
history of who moved what. It was rejected because the user edits a cell,
not a journal, and a ledger needs collapsing to show a month's Filled.
Stored balances were rejected because every change to a transaction would
have to update them.

### 2. To assign is worked out, not booked

```
budget money  = balance of Everyday + Savings accounts (archived included)
                + sum(open tab balances)   (owed to us > 0, owed by us < 0)
pot(M)        = sum(fills, start..M) - net outflow(pot's categories, start..end of M)
waiting       = net flow of uncategorized rows in budget accounts since start
                (no internal transfers, no split parents, no value adjustments)
to_assign     = budget money - sum(pot balance incl. all later fills) - waiting
```

Everything not in a pot and not waiting lands in To assign by
construction. That covers money in Income categories,
external transfers without a category, value adjustments on budget accounts,
and all money from before the start month.

Tabs are treated as small accounts inside the budget money. A tab's balance
is the negated sum of its rows in any account, the off-bank "Paid by others"
account included (see `repayment-tabs`). Lending 30.00 to Jan from "Crelan"
moves money from one part of the budget money to another, so To assign
stays put; Jan's repayment moves it back. A covered entry (Sarah paid 15.00
of takeout) puts -15.00 on Sarah's tab and 15.00 of spending in the
Takeaway pot: budget money and the pot both drop, so To assign stays put and
the pot needs filling like after any purchase. Repaying Sarah is again a
move inside the budget money. Without this, a covered entry raised To
assign until the repayment, and lending lowered it until the money came
back. So
the first To assign is the whole liquid balance, which is what the user puts
into pots on day one.

For the shortfall at a past month's end, To assign is taken at that date:
budget money at the end of M, minus pot balances with fills through M only,
minus waiting at the end of M. Today's To assign also subtracts fills of later
months, so filling January early lowers it straight away (see the
"Filling next month early" spec scenario).

*Alternative:* booking income into To assign as a separate flow. It was
rejected because any row that is not classified breaks the balance. Here the
balance holds by definition: an Income category is simply not a pot. Income
that isn't marked lands in a pot without a rule, where it shows as a
positive balance instead of disappearing.

### 3. Every category is a pot

`Category.budget_kind` takes `top_up`, `add_monthly`, `yearly`, `target`
(By date), `save_up`, `bills`, `manual` and `income`. `manual` is shown as
"No rule" and is the default; there is no `none`. A loan's payment category
stays `bills`, with its lines from the loans, as today.

A new boolean `Category.covers_subcategories` says whether a top-level
category is one pot for its subcategories or groups them. Giving a parent a
rule sets it; removing the rule leaves it as it is. One helper maps each
category to where its money goes:

```
tab or tab group                 -> outside envelopes
income (or under an income parent) -> To assign
subcategory of a covering parent -> parent's pot
anything else                    -> its own pot
```

The category serializer enforces: no rule on a subcategory of a covering
parent, no covering while a subcategory has a rule, no Income under a
covering parent, and subcategories of an Income parent are Income.

Combining a parent adds each subcategory's fills into the parent's fill of
the same month and deletes theirs, so every balance sum is kept. Splitting
leaves the fills where they are; each subcategory's pot then counts its own
spending since the start month, and the split preview returns those
balances so the dialog can show them.

*Alternative:* an explicit `none` kind for categories outside envelopes,
spending from To assign. It was rejected because the user wants every
category to be a pot: money spent anywhere has to come out of an envelope,
and a pot without a rule covers that with Fill all.

*Alternative:* deriving covering from the rule. It was rejected because
removing a parent's rule would then split it and push its subcategories'
past spending into new, negative pots.

### 4. Rule amounts reuse the existing tables

- Top up to, Add each month and Save up to use `CategoryLimit`: default
  history with `from_month`, plus month overrides, unchanged. A nullable
  `cap_cents` on default rows holds Save up to's maximum, so the maximum has
  the same history as the amount.
- Yearly and By date use `YearlyBudget`, unchanged. Lowering a yearly
  amount through Move writes the viewed year's row, the same path as
  editing the amount ("applies to that year and later").
- Bills use `Bill`, and loans use `loan_bills.loan_lines`, unchanged.

### 5. Proposals are pure functions in `budgets/rules.py`

`proposal(kind, month, amounts, carry, filled_before_in_year, payments)`.
`carry` is the pot's balance at the end of the previous month, 0 in the
start month. The formulas are in the `fill-rules` spec. Divisions round up
to the cent, so a yearly amount is reached exactly, and the last month
recalculates the rest. They are pure, so the scenarios in the specs become
table tests.

### 6. One month calculation: `budgets/envelopes.py`

`envelope_month(month, today)` returns the rows (pot, rule summary, Filled,
Spent, Available, carry, proposal, below-proposal flag, bill states for
Bills pots), the groups with their "(direct)" rows, the Income row with
what it brought in, the headline (To assign, shortfall,
waiting, totals, verdict) and the attention items (shortfall, below zero,
By date short, missed bills). It runs a fixed set of grouped queries:

1. fills by category through the month;
2. fills by category in the month's year before the month;
3. net outflow by category from the start month to the end of the previous
   month, and in the month;
4. budget account balances now and at the last two month-ends;
5. waiting at those dates.

Bill rows keep using `bills.bill_rows`. `month.py` becomes a thin wrapper,
so the MCP tool and the view keep their entry point. `reports/overview.py`
reads the headline and attention from it. `summary.py`'s limit totals,
`attention_categories`, `attention_yearly`, the pace code and target states
in `yearly.py` are deleted.

### 7. External transfers

A transfer is external when exactly one side is a budget account. The
category rules in `transactions` change in two ways. Setting a category on
the budget side of an external transfer keeps `transfer_counterpart`.
Setting one on the other side is rejected. Envelope spending sums every row
with a category, so a categorized external transfer counts in its pot
without further changes. The spending report keeps excluding transfers, as
its spec says, so investing is not reported as spending. The category picker
offers categories as well as accounts on an external transfer's budget side.

### 8. API

Under `/api/budgets/`:

- `GET envelopes?month=` returns the month calculation;
- `PUT fills/<category>/<month>` takes `{amount_cents}`;
- `POST fills/<category>/<month>/autofill`;
- `POST fill-all` takes `{month}` and returns `{changed: [{category, month,
  before, after}]}`;
- `PUT fills` takes a batch, for Undo;
- `POST move` takes `{month, from, to | null, amount_cents,
  lower_yearly}`;
- `GET/PUT settings` keeps `start_month`, with moving it and the switch-over
  (`GET switch-over` returns the monthly budgets, removed caps and the
  Income suggestions: categories with a net inflow over the twelve months
  before the start month; `POST switch-over` takes the start month, Top up
  to or Add each month per monthly category, and the categories to make
  Income);
- `GET categories/<id>/split` previews each pot's balance after splitting,
  `POST categories/<id>/split` and `POST categories/<id>/combine` do it.

Each write returns the month's fresh headline, so the client updates To
assign without a second request.

### 9. Frontend

- The month view of `BudgetsPage` is rebuilt as an `EnvelopeTable`. It has
  a headline Panel (To assign big, shortfall, waiting, Filled and Spent,
  Fill all, verdict), Needs a look, and rows with name and rule caption, a
  `FillCell` (inline number input: Enter or blur saves, Escape cancels, Tab
  goes to the next cell), Spent, Available and a `PotMenu` (Autofill with
  its amount, Move).
- `MoveDialog` holds the destination combobox (pots and To assign), the
  amount, and the yearly box only for Yearly sources.
- `SwitchOver` is shown while there is no start month.
- Saves update the cell and headline from the response, with no
  full-page reload.
- `FillCell` reads sums (`+ - * /`, parentheses) with a small parser of its
  own, never `eval`, and rounds to cents.
- `MoveDialog` has a "cover" mode for a pot below zero: the destination is
  fixed, the source is picked, and the amount starts at what brings the pot
  to zero.
- Autofill, Fill all, Move and Cover from show a toast with Undo instead of
  a confirmation. Undo sends the previous fills through `PUT fills`; the
  client knows them from the rows, so no new endpoint is needed. A Move
  that lowered a yearly amount has no Undo.
- Fill all is hidden for months before the current one. To assign is
  today's figure in every month, labelled "Today" outside the current one.
- `BudgetEditor` and `BudgetSheet` get the rule kinds, No rule and Income
  in one choice, and Save up to's maximum. Their wording changes from limit
  to rule, and Remove pot becomes Remove rule. A parent's editor offers
  "Make one pot for <Parent>" or "Split into subcategory pots".
- The table drops the No pot group. A grouping parent lists its own pot as
  "<Parent> (direct)" when it has a fill, spending or a balance, and Income
  categories collapse into one "Income" row at the end.
- `SwitchOver` lists the Income suggestions, ticked.
- On phones, rows stack as in the spec, and the fill field uses
  `inputMode="decimal"`.
- The Year view keeps its structure. It gets the new kinds in
  `PlanBudgetEditor`, "planned fills" wording and a Filled column.

### 10. Forecast

`forecast.py`'s budget items become:

- Top up to and Add each month: spread Available today over the rest of the
  month, then the rule's amount per later month;
- Yearly: unchanged, spreading what is left of the year's amount;
- By date: the amount minus what was spent since the previous due date, on
  the due date;
- Save up to and No rule: nothing.

The cap-inside-a-parent and Bills-under-a-parent exclusions are deleted.
Without a start month, Available today is taken as the rule amount minus
the month's spending, so the forecast behaves as before the switch-over.

### 11. Year plans

`PlanBudget.kind` takes the new values, and `cap_cents` is added. In
`plans.py`, `_year_cents` covers `add_monthly` and `save_up` (twelve
months, like monthly) and `manual` (No rule, nothing), and drops the cap
counting. Drafts don't set Income or covering; they follow the real budget.
The actuals add filled-in-year per pot. In `apply.py`, the cap is written.
"Expenses" wording becomes "planned fills".

## Risks / Trade-offs

- Money owed to the household counts as available before it comes back.
  If it never does, the user settles the tab outside the account into a
  category, which turns it into that pot's spending. The headline says how
  much of the budget money is on tabs, so it is never hidden.

- [Editing an old transaction or fill changes past month figures,
  including past shortfalls.] → This is intended: the figures always follow
  the ledger. The two-month-end warning reads past month-ends live, so fixing
  history can make it go away.
- [Income that isn't marked lands in a pot without a rule.] → The
  switch-over suggests Income for categories that brought in more than they
  spent, and such a pot shows its money as a positive balance, never lost.
- [Making a pot Income deletes its fills, so past months of that pot
  disappear and their money shows in To assign's history.] → The
  confirmation dialog says so. This is rare, and simpler than tracking when
  a pot existed.
- [Every category with spending and no rule goes below zero until it is
  filled, so the first months show many negative pots.] → Fill all covers
  them (a pot without a rule proposes what brings it back to zero), and
  switching over to next month avoids a first month that is half spent.
- [All households switch at once, and a household that does not want
  envelopes loses limit budgeting.] → The instance has a few invited
  households. Nothing is lost: rules keep every amount, and the switch-over
  asks before anything starts. The user agreed to this.
- [The derived To assign includes the whole liquid balance, savings
  included, so it starts large.] → This is intended (the buffer becomes a
  pot). The switch-over says that To assign starts with all the money in
  Everyday and Savings.
- [The calculation queries grow with the number of months since the start.]
  → The queries are aggregates over indexed (category, date) and (account,
  date) columns, with a handful of queries per request. If needed later,
  this can be revisited with month-end snapshots without changing the API.
- [A large frontend rewrite of the busiest page.] → The page is built in
  slices (table, cell, menu, Move, switch-over), each with tests. The old
  list components are removed only when the table is in place.

## Migration Plan

1. Schema migration: add `PotFill`, `CategoryLimit.cap_cents`,
   `PlanBudget.cap_cents` and `BudgetSettings.removed_caps`, and widen the `budget_kind` choices with the
   `none` default.
2. Data migration, per household:
   - a monthly category with any limit becomes `top_up`; one without becomes
     `none`;
   - a subcategory with a budget under a parent with a budget loses its
     limits, yearly amounts and bills, becomes `none`, and is recorded (name and
     what it held) in a new JSON field `BudgetSettings.removed_caps`, so the
     switch-over can show it;
   - draft `PlanBudget` rows: `monthly` becomes `top_up`, and caps are
     dropped likewise;
   - `start_month` is cleared.
3. Deploy. Each household's Budgets page shows the switch-over. Until a
   start month is chosen, the Overview tile shows spending only, and the
   forecast behaves as before.
4. Update `openspec/config.yaml`'s project context to describe envelope
   budgeting.
5. A later schema and data migration (every category is a pot): add
   `Category.covers_subcategories` and the `income` kind; `none` becomes
   `manual` (No rule); a top-level category with subcategories and a rule
   becomes covering. Nothing becomes Income by itself; the switch-over
   suggests it. Reverse: `manual` and `income` become `none`, and the field
   is dropped. This runs after step 2's migration, which is not deployed
   yet, so a database that already ran it is handled the same way.

Rollback: the reverse data migration maps `top_up`, `add_monthly` and
`save_up` to `monthly`, and `manual`, `income` and `none` to monthly
without limits.
It drops fills and caps. Removed subcategory caps are not restored. A
backup taken before deploying covers that.

## Open Questions

- The exact wording of rule captions and the switch-over text. These can be
  settled while building, inside the scenarios' examples.
