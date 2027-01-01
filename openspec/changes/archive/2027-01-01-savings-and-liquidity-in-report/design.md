# Design

## Context

`spending_report` already calls `saving_by_month` for In vs out, per month.
`net_worth_months` in `reports/liquidity.py` computes each month's change per
source from `month_end_balances`, "liquid" being the Everyday and Savings
tiers. `liquidity.py` imports `months_in` from `report.py`.

## Goals / Non-Goals

**Goals:**
- One calculation per figure: saving from `saving_by_month`, liquidity from
  the same code as the Liquidity view.

**Non-Goals:**
- Splitting expenses into saving and spending rows. The sections keep adding
  up to Net.

## Decisions

### D1. Saved is Net plus Into saving
Pension and principal stay in their expense categories and are added back
below Net. The alternative, moving them to their own section, would split a
mortgage payment over two places, and a category's row would no longer match
the transactions behind it.

A matched loan payment is never a transfer (transfers aren't candidates for
matching), so its principal is always in the expenses and is not added back
twice.

### D2. Liquidity is the balance change, not a formula on Net
Net minus transfers out would be another definition of the same idea, and
would differ from the Liquidity view through tabs and value adjustments. The
balance change is what the accounts show. The cost is that Net and Liquidity
don't reconcile within the table, which the transfers and tabs explain.

### D3. Share the liquid change
`month_changes(history)` in `reports/balances.py` returns each month's change per
source, or None for the first month. Both `net_worth_months` and
`spending_report` use it, and can import it without a cycle.

### D4. Response
Added to the report: `into_saving` and `saved`, in the shape of `net`
(`cents`, `total_cents`, `avg_cents`), and `liquidity` in the same shape with
null for months without a figure; its total is null when no month has one, and
its average covers the full months that have a figure, at least two of them.
`savings_rate` keeps its name and shape with its new meaning, so the MCP tool
and the page agree without a second rate.

### D5. The table's closing rows
Saved is the strong row, with its rate small and muted under the amount, so
the two read as one figure and the table gains two rows at most. Net keeps its
green for a positive amount, Saved gets the same, and Liquidity is signed in
the normal text colour: a drop is often a move to investments, not bad news.

## Risks / Trade-offs

- [Net and Liquidity differ and it looks like a mistake] → The row has
  the caption "Everyday + Savings", also on a phone, and its name a tooltip: "Everyday and Savings balances, up or down. Transfers to
  investments count here, not in Net."
- [Old savings rates change] → Intended; the release has no stored rates.
- [`month_end_balances` walks the whole history] → The Overview and the
  Liquidity view already do this per request; it is one grouped query.
