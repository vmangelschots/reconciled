# Proposal

## Why

On the Budgets page a row's name and its ⋯ menu both open the budget sheet,
so the name does nothing the menu doesn't. What a user usually wants from a
name is "show me what went into this": every transaction in that category,
across all accounts, where they can fix categories, notes and splits. Today
that takes picking an account in Transactions, setting the category filter
and the dates, and repeating it for each account.

## What Changes

- Clicking a row's name on Budgets opens Transactions on a new **All
  accounts** view, filtered to that row's category and the viewed month. It
  shows exactly what makes up the row's Spent: a pot with its subcategories
  that spend from it, a parent group with all its subcategories, a single
  subcategory or income category on its own.
- The sheet stays one click away in the ⋯ menu ("Open <name>"). Parent
  groups, subcategories that spend from their parent and income rows, which
  have no menu today, get one, so every row works the same. Every menu also
  offers "Transactions in <Month>".
- On a phone, tapping a row's name opens its transactions too; tapping the
  rest of the row (outside Filled and the menu) still opens the sheet.
- **All accounts** ledger: the transactions of every account in one list,
  with an Account column, the usual filters and inline editing, and no add
  form. Its address carries the category and the dates, so the view can be
  linked to, reloaded and shared.
- The ledger's category filter can include a category's subcategories
  ("Include subcategories"), in every ledger, so a parent shows what spends
  from it.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `budget-overview`: a row's name opens its transactions instead of the
  sheet; the sheet moves to the ⋯ menu, which every row now has; the phone
  row's taps change to match.
- `transactions`: a new All accounts ledger, a category filter set from the
  address, and a filter that can include subcategories.

## Impact

- Frontend: `EnvelopeTable` rows (name links, menus for group, covered and
  income rows, phone row tap), `PotMenu` (a Transactions item),
  `TransactionsPage` (All accounts mode, Account column, category and
  subcategory filter from the address), `App.jsx` route.
- Backend: the transactions list gains a `with_subcategories` flag next to
  `category`. Listing without `account` already returns every account's
  rows; no model or migration changes.
- No change to the budget sheet itself, Needs a look (still opens the
  sheet), the MCP server or backups.
