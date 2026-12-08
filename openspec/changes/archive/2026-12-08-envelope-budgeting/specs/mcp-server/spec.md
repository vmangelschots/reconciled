# Spec Delta

## MODIFIED Requirements

### Requirement: A month's budget
A tool SHALL return a month's envelopes with the same figures as the Budgets
page: per pot its rule or "no rule", Filled, Spent, Available and Autofill's
proposal, with bills' paid and unpaid state, plus what Income categories
brought in, To assign, the shortfall, the money
waiting for a category and the month's totals. Before the start month it
SHALL say envelopes haven't started and return the month's spending per
category.

#### Scenario: Current month
- **WHEN** a client asks for this month's budget
- **THEN** each pot's Filled, Spent, Available and proposal match the
  Budgets page, along with To assign, the shortfall and the totals

#### Scenario: A parent covers its subcategories
- **WHEN** "Groceries" covers its subcategories and they have spending
- **THEN** the subcategories' spending counts in "Groceries"'s Spent and
  isn't counted a second time in the totals

#### Scenario: Yearly budgets
- **WHEN** the household has Yearly pots
- **THEN** each one is returned with its year amount, what was filled of it
  this year and what it holds

#### Scenario: Before the start
- **WHEN** a client asks for a month before the start month
- **THEN** the tool says envelopes start in the start month and returns
  that month's spending per category
