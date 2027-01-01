# Tasks

## 1. The figures (backend)

- [ ] 1.1 Move the per-source month change to `reports/balances.py` and use it from `net_worth_months`; verify the existing liquidity tests pass unchanged
- [ ] 1.2 Add `into_saving`, `saved` and `liquidity` to `spending_report` and base `savings_rate` on Saved; verify with tests for every scenario of "Net and saved" and "Liquidity in the table", including a period starting at the first month, the current month, averages, and equality with the Liquidity view's figure
- [ ] 1.3 Update the MCP spending report tool's description to say what the saving rate and liquidity are; verify the MCP tests pass

## 2. The page (frontend)

- [ ] 2.1 Show Net, Into saving, Saved with its rate, and Liquidity at the end of `SpendingTable`; verify with component tests for a period with and without saving, a month without income, and a month without a liquidity figure
- [ ] 2.2 Add Liquidity to the summary line in `ReportsPage`; verify with page tests, also without a rate or a liquidity figure
- [ ] 2.3 Verify `npm test`, `npm run lint` and `npm run build` pass

## 3. Integration check

- [ ] 3.1 Run `python manage.py test` in `backend/` against Postgres; verify all pass
- [ ] 3.2 With the `run-reconciled` skill, open Reports at phone and desktop width with the demo household; verify by screenshot that the closing rows are readable, and that Liquidity matches the Liquidity view for the same months

## Workflow follow-up

- Work on branch `change/savings-and-liquidity-in-report`, committing per task group.
- Archive the change on its branch before the PR is merged. The PR says `Fixes #111`.
