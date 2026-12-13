# Tasks

## 1. Model and API

- [x] 1.1 Add `condition_reserve` (FK to Category, SET_NULL) and
  `condition_percent` (0–99) to `Category`, in one migration.
- [x] 1.2 Accept and validate `condition` on the rule PUT:
  - only Top up to, Add each month or Save up to;
  - a reserve, and not the pot itself;
  - a percentage from 0 to 99.

  Clear the condition when the kind changes.
- [x] 1.3 Clear conditions when their reserve is unmarked. Return a
  reserve's dependent pots from `GET /api/categories/<id>/reserve/`.
- [x] 1.4 Tests from "A condition on a reserve" and "A condition without
  its reserve".

## 2. Proposals

- [x] 2.1 In `rules_for`, reduce the month's amount when the reserve's
  total at the end of the month before (or the day before the start
  month) is below its goal. Record `reduced_percent` and `reserve_id` on
  `Rule`. Compute reserve totals once per month.
- [x] 2.2 Return `rule.condition` with `holds` in the envelopes response
  and the MCP month's budget tool.
- [x] 2.3 Tests from "What a condition proposes" and "A condition is
  checked at the month before":
  - half of Top up to;
  - 0% Add each month;
  - Save up to keeps its maximum;
  - a December amount;
  - a full reserve;
  - a drop in March;
  - filled back up;
  - the MCP scenario.

## 3. Forecast and plans

- [x] 3.1 Forecast: later months spread the reduced amount while the
  reserve is below its goal today.
- [x] 3.2 Year plans: count the full amount, and add the condition to the
  row's caption.
- [x] 3.3 Tests from the forecasting and year-plans scenarios.

## 4. Budgets page

- [x] 4.1 Rule editor:
  - "Fill less while a reserve is below its goal", with a reserve picker
    and a percentage, 50% by default;
  - the no-reserve hint;
  - a toast on save.
- [x] 4.2 Row caption: the reduced amount with the percentage and "Buffer
  below goal", or the muted "50% while Buffer is below goal".
- [x] 4.3 The reserve's sheet: a dialog listing the dependent pots before
  it is unmarked.
- [x] 4.4 Frontend tests for 4.1–4.3.

## 5. Backup, demo and checks

- [x] 5.1 Back up and restore conditions, remapping the reserve. Restore
  older backups without conditions. Tests from the data-backup scenarios.
- [x] 5.2 Demo seed: "Spending money" at 50% while Buffer is below its
  goal.
- [x] 5.3 Run backend and frontend tests, lint and build. On the real-data
  copy, set the condition on the household's spending money and check
  that a buffer below its goal halves next month's proposal.
- [x] 5.4 Add conditions to `openspec/config.yaml`'s budgeting context.

## 6. Buffers: one goal, no linked accounts

- [x] 6.1 A buffer's goal from its rule: Save up to's maximum or Top up to's
  amount in the month. Use it for "below its goal", the envelopes response
  (`reserve` without `accounts`), the Liquidity view and the condition
  check at the month before.
- [x] 6.2 Reject marking a pot without Save up to or Top up to as a buffer,
  and reject switching a buffer's rule to another kind or removing it
  ("Unmark it as a buffer first").
- [x] 6.3 Migration: unmark reserves without a maximum and clear the
  conditions on them, drop `reserve_goal_cents`, delete `ReserveAccount`.
  Remove the linked-account API, serializer fields and code.
- [x] 6.4 Backup format 6 with a converter: drop reserve links and goals,
  unmark reserves without a maximum. Tests from the data-backup scenarios.
- [x] 6.5 Backend tests from "Buffer pots", "A buffer below its goal" and
  "Buffer money"; update the reserve and liquidity tests.

## 7. Budgets page: editor, captions and labels

- [x] 7.1 Move the condition into BudgetEditor: "While [buffer] is below its
  goal, fill [Half | A quarter | Nothing | Custom]", sent with the rule's
  PUT. Offer it only when another buffer exists. Remove the condition
  form from PotSettings.
- [x] 7.2 The Buffer toggle: on Save up to or Top up to it saves at once; on
  other pots it switches the rule editor to Save up to and marks the pot
  when the rule is saved. Remove the goal and account form and its copy.
- [x] 7.3 Captions keep the rule's full amount, adding "halved / paused / N%
  while <buffer> is below goal". Labels beside the name: "Buffer", "€N
  below goal", and "Halved / Paused / N%" while a condition holds. The
  sheet's proposal line adds the same word. Year plan rows use the same
  caption text.
- [x] 7.4 The unmark dialog says "<pots> will no longer fill less; its/their
  condition is removed".
- [x] 7.5 Frontend tests for 7.1–7.4; update the reserve and condition
  tests.

## 8. Names and Needs attention

- [x] 8.1 Buffer money and planned money in the Liquidity view, the Overview
  ("Buffer money down €N in 3 months"), the budgeting context and the MCP
  tool (keys `buffer`, `buffer_money`, `planned_money`, and its
  description).
- [x] 8.2 Needs attention and Needs a look: "<buffer> €N below goal · <pot>
  halved, …" while a buffer's condition holds for pots this month, after
  buffer money falling, opening the buffer's sheet.
- [x] 8.3 Tests from the overview, liquidity-report and mcp-server
  scenarios.

## 9. Demo and checks

- [x] 9.1 Demo seed: the buffer without a bond link or separate goal.
- [x] 9.2 Run backend and frontend tests, lint and build. Check the Budgets
  page, a sheet, the Liquidity view and the Overview at desktop and phone
  width in the demo, and the halving on the real-data copy.
- [x] 9.3 Update `openspec/config.yaml`'s budgeting context with buffers,
  buffer money and conditions.
