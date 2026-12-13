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

- [ ] 3.1 Forecast: later months spread the reduced amount while the
  reserve is below its goal today.
- [ ] 3.2 Year plans: count the full amount, and add the condition to the
  row's caption.
- [ ] 3.3 Tests from the forecasting and year-plans scenarios.

## 4. Budgets page

- [ ] 4.1 Rule editor:
  - "Fill less while a reserve is below its goal", with a reserve picker
    and a percentage, 50% by default;
  - the no-reserve hint;
  - a toast on save.
- [ ] 4.2 Row caption: the reduced amount with the percentage and "Buffer
  below goal", or the muted "50% while Buffer is below goal".
- [ ] 4.3 The reserve's sheet: a dialog listing the dependent pots before
  it is unmarked.
- [ ] 4.4 Frontend tests for 4.1–4.3.

## 5. Backup, demo and checks

- [ ] 5.1 Back up and restore conditions, remapping the reserve. Restore
  older backups without conditions. Tests from the data-backup scenarios.
- [ ] 5.2 Demo seed: "Spending money" at 50% while Buffer is below its
  goal.
- [ ] 5.3 Run backend and frontend tests, lint and build. On the real-data
  copy, set the condition on the household's spending money and check
  that a buffer below its goal halves next month's proposal.
- [ ] 5.4 Add conditions to `openspec/config.yaml`'s budgeting context.
