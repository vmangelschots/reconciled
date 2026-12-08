# Tasks

## 1. Reserves and saving in the model

- [ ] 1.1 Add `is_reserve`, `reserve_goal_cents` and `counts_as_saving` to
  `Category`, and a `ReserveAccount` link table, in one migration with
  defaults off.
- [ ] 1.2 Validate reserves in the category serializer and API. Reject
  Income, subcategories inside a covering parent, a missing or zero goal,
  budget-tier, archived or already-linked accounts. Unmarking clears the
  goal and links. Archiving an account drops its link.
- [ ] 1.3 Tests for 1.1–1.2, from the "Reserve pots" and "A reserve's
  linked accounts" scenarios.

## 2. Free money and reserve totals

- [ ] 2.1 In `budgets/envelopes.py`, add `free_money(at)`/`earmarked(at)`
  for month ends and today, and a reserve's total and amount below its goal.
- [ ] 2.2 Return `free_cents`, `earmarked_cents` and each pot's `reserve`
  in the envelopes response and in the MCP month's budget tool.
- [ ] 2.3 Tests from "Free money", "A reserve below its goal" and the MCP
  scenario.

## 3. Saving share

- [ ] 3.1 Compute the saving share per month: money out on categories that
  count as saving, through split parts, plus the principal of installments
  matched that month.
- [ ] 3.2 Add `saving_cents` per month to the money in/out figures.
- [ ] 3.3 Tests from "The saving share of money out": pension, interest
  isn't saving, an unmatched payment.

## 4. Liquidity endpoint

- [ ] 4.1 `GET /api/reports/liquidity/`: net worth per month end with tier
  deltas and saving; free money per month end from the start month on, with
  reserves. Use one grouped query for fills and outflow, not one per month.
- [ ] 4.2 The plan part: the current plan's income and planned fills per
  month, where free money is heading by December, and `has_income`.
- [ ] 4.3 Before envelopes, return net worth only.
- [ ] 4.4 Tests from the liquidity-report scenarios: sources add up,
  spending a saved-up pot, before the start, heading up and down, no
  income lines, no start month.

## 5. Needs attention

- [ ] 5.1 Add "Free money down €N in 3 months" after the lasting shortfall,
  linking to Reports' Liquidity view.
- [ ] 5.2 Tests: three falls, one month up, too early.

## 6. Budgets page

- [ ] 6.1 Budget sheet: a Reserve toggle with goal and off-budget account
  picker, and its toast. Counts as saving for normal categories. The
  principal note for a loan's payment category.
- [ ] 6.2 Pot row caption: "Reserve · €X of €Y" and "€N below goal" in the
  secondary colour.
- [ ] 6.3 Frontend tests for 6.1–6.2.

## 7. Reports page

- [ ] 7.1 Add the Liquidity view beside Spending and In vs out, following
  the report's period.
- [ ] 7.2 Net worth section: per month total, change and tier parts, and
  "€N into saving".
- [ ] 7.3 Free money section: a chart of free and earmarked money, the
  "since <month>" line, the reserves list, and the before-the-start note.
- [ ] 7.4 This year's plan section: months with income, planned and the
  difference, over-income months marked, the heading line, the no-income
  prompt and the link to the plan.
- [ ] 7.5 In vs out: the saving shade, its legend, and the tooltip and
  table figures when there is saving.
- [ ] 7.6 Phone layout: stacked sections, no sideways scrolling, latest
  month first.
- [ ] 7.7 Frontend tests for 7.1–7.6.

## 8. Overview, backup and demo

- [ ] 8.1 Overview: render the new attention line with its link.
- [ ] 8.2 Backup and restore of reserves, links and saving marks; restore
  older backups with the defaults. Tests from the data-backup scenarios.
- [ ] 8.3 Demo seed: a "Buffer" reserve with a goal and a linked bond
  account, and a pension category that counts as saving.

## 9. Checks

- [ ] 9.1 Run backend and frontend tests, lint and build. Check the
  Liquidity view on the real-data copy (`reconciled_real`) at desktop and
  phone width.
- [ ] 9.2 Update `openspec/config.yaml`'s budgeting context with reserves
  and free money.
