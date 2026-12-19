# Proposal

Issue: #100

## Why

The demo household receives two salaries and child benefit every month, but
the forecast says "No income expected": the seed creates no expected items.
The Forecast and the Overview's Everyday chart then only go down, and the
forecast's expected-income features (paydays on the chart, a late salary
expected tomorrow, the Expected panel) never show.

## What Changes

- The seed adds three expected in items, recognised by their category: both
  salaries in Salary (on the 25th and the 28th) and child benefit in Child
  benefit (on the 9th), with the amounts the history pays.
- The two salaries' amounts stay more than 25% apart, so a payment of one is
  never recognised as the other.

Out of scope: expected out items, and changes to how the forecast recognises
items.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `demo-environment`: "Demo data looks like a real household" also requires
  expected income, so the forecast counts income as expected.

## Impact

- `backend/core/management/commands/seed_demo.py` and its tests.
