# Tasks

## 1. Household structure

- [x] 1.1 Replace the accounts, category tree, rules, bills and yearly budgets in `seed_demo` with the household from design.md, described as data tables; verify `python manage.py seed_demo --reset` runs and the envelope month lists every pot kind the spec names
- [x] 1.2 Set up the mortgage with `set_up_loan` (setup four months back, paid from the joint account) so its installments show in Bills and the Forecast; verify with a test that the loan exists and its payment category is Mortgage

## 2. History

- [x] 2.1 Add the recurring-payment table and the deterministic variation (fixed-seed `random.Random`, keyed on months back); generate rows from four months back up to today; verify with tests that each of the last four months has salary, paid bills and groceries from several shops with varying amounts, and that no row is dated after today
- [x] 2.2 Add the one-off table (garage bill this month, holiday booking before the start month, dentist, gifts, furniture) and keep Car maintenance the only pot below zero; verify with the envelope test asserting the below-zero list
- [x] 2.3 Add the mortgage payments on the 2nd and run `sync_loan`; verify with a test that every due installment since setup is matched

## 3. Linked rows and Review

- [x] 3.1 Add monthly transfers (joint → daily account, joint → savings, joint → Visa payoff) linked with `link_pair`; verify with a test that each has a counterpart and neither side has a category
- [x] 3.2 Add a supermarket receipt split over Groceries and Household goods with `save_split`; verify with a test that the parent has two parts summing to its amount
- [x] 3.3 Add the Tabs group with Neighbours (lent, partly repaid) and Work expenses (advanced, reimbursed); verify with a test that Neighbours has an open balance
- [x] 3.4 Add the recent Review rows (a history guess, an uncategorized shop, an incoming transfer to mark); verify with a test that the Review queue is not empty

## 4. Determinism, tests and docs

- [x] 4.1 Rewrite `tests_seed_demo.py` for the new household (counts, reset, second run, buffer and condition, determinism: two resets on the same day give identical transactions); verify `python manage.py test core` passes
- [x] 4.2 Update `k8s/test/README.md` and `.claude/skills/run-reconciled/SKILL.md` where they describe the demo's contents; verify by reading them against the seed
- [x] 4.3 Run the full backend test suite and check Overview, Budgets, Bills, Review, Reports and the Forecast in the running app at desktop and phone width with the `run-reconciled` skill; verify every page shows current, believable data

## Workflow follow-up

- Archive the change on its branch before the PR is merged.
- Open the PR with `Fixes #97`.
