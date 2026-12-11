# Design

## Context

- **Budgets rows** (`frontend/src/components/envelopes/EnvelopeTable.jsx`)
  - Every row's name is a button that calls `actions.open(id)`, which opens
    the budget sheet. This covers `PotRow`, `GroupRow`, `CoveredRow` and the
    rows inside `IncomeRows`.
  - Only `PotRow` has a menu (`PotMenu`). Its last item is "Open <pot>".
  - The viewed month lives in the address (`/budgets?month=YYYY-MM`), so
    browser Back returns to it.
- **Ledger** (`frontend/src/pages/TransactionsPage.jsx`, ~940 lines)
  - It is one account at a time, at `/transactions/:accountId`.
  - Its filters are `dateFrom`, `dateTo`, `category` and `search`. Only the
    dates can come from the address (`?from=YYYY-MM-DD&to=YYYY-MM-DD`).
  - `/transactions` redirects to the last opened account.
- **Transactions API** (`backend/transactions/views.py`)
  - `GET /api/transactions/` already treats `account` as optional. Without
    it, it lists every account's ledger rows except the off-bank tab account.
  - `category=<id>` matches the transaction's own category or any split
    part's category. It matches exactly that category, not its
    subcategories.
  - The list is not paginated.
  - Rows carry `account` (an id) but not the account's name.
- **What a row's Spent counts** (built in `frontend/src/lib/envelopes.js`)
  - A top pot with `spenders`: the pot and its subcategories that spend from
    it. Each spender is also listed as a `covered` row.
  - A parent whose subcategories have their own pots: a `group` row. Its
    `potIds` are the parent and its children. When the parent has its own
    pot, that pot is listed as an indented pot row and counts only the
    parent.

## Goals / Non-Goals

**Goals:**
- Clicking a row's name lands on a list whose rows add up to that row's
  Spent, from every account, editable in place.
- The budget sheet stays reachable from every row.
- The link is a plain address, so Back, reload and sharing it all work.

**Non-Goals:**
- No "All accounts" entry in the sidebar or the account pills. The view is
  reached by links. A nav entry can follow if it turns out to be wanted.
- No pagination. The ledger is unpaginated today, and these links always
  carry a month.
- No change to the sheet's contents, to Needs a look (still opens the
  sheet), or to the Year view.
- Tab rows (the off-bank account) are not shown. They stay on the tab's
  page, as in every ledger.

## Decisions

### Address: `/transactions/all?category=<id>&subcategories=1&from=…&to=…`

- **Route**
  - `transactions/all` is a static route, so React Router ranks it above
    `transactions/:accountId`.
  - `all` can never collide with a numeric account id.
- **Parameters**
  - `category` sets the filter.
  - `subcategories=1` turns Include subcategories on.
  - `from` and `to` already exist.
  - An unknown or malformed category is ignored, like malformed dates.
- **Alternative considered:** `?categories=12,14,15`, an explicit list of
  ids. The filter control can't show a list of ids, and "Food + its
  subcategories" is what the user means. One category plus a flag keeps the
  filter honest about what it shows.
- **The month on Budgets** becomes the first and last day of that month in
  `from` and `to`. A new `monthRange(month)` helper in `lib/months.js` gives
  those dates.

### The link from each row

Each row passes `{ category, subcategories }` to the link, matching what its
Spent counts:

| Row | category | subcategories |
| --- | --- | --- |
| pot with spenders | pot | on |
| pot without spenders (leaf, or a subcategory pot) | pot | off |
| indented parent pot inside a group | parent | off |
| group row | parent | on |
| covered row | the subcategory | off |
| income row | income category | on when it has subcategories |

The flag is only sent when it is on. A leaf with the flag on would match the
same rows anyway.

### Backend: `with_subcategories=1` on the list

- When the flag is set and `category` is given, the filter becomes
  `category_id__in=[id, *children]`, matching both the transaction's own
  category and its parts' categories, as today.
- Categories are two levels deep (parent/subcategory), so one query for the
  children is enough.
- It is a separate flag so every existing caller of `?category=` keeps its
  exact match.

### All accounts mode inside `TransactionsPage`

- Routing `transactions/all` to the same component with `accountId = "all"`
  reuses the filters, inline category editing, notes, splits and row
  actions.
- These are hidden in that mode:
  - the add form and the empty-ledger Import offer
  - Set value, Import portfolio and the loan schedule link
  - the account pills
- In that mode it does not:
  - call `setLastOpened`
  - fetch an account
  - redirect for an unknown account
- The list call leaves out `account`.
- **Account column**
  - It sits between Date and Payee. On a phone it becomes a muted line under
    the payee.
  - It links to that account's ledger.
  - Archived accounts aren't in the accounts context, so the serializer adds
    a read-only `account_name`.
- **Per-row account rules.** The transfer targets offered in a row's
  category picker, and the loan adjustment rules, depend on the row's
  account. In All accounts mode they use `transaction.account` instead of
  the page's `accountId`.
- **Alternative considered:** a separate `AllTransactionsPage`. It would
  duplicate the optimistic category editing, split editor and row actions,
  which are the riskiest code in the ledger. A mode is less code and keeps
  both ledgers behaving the same.

### Include subcategories in the filter

- The control is a small toggle next to the category picker. It shows only
  when the chosen category has subcategories (from `listCategories`).
- Picking a parent turns it on, and picking a leaf hides it.
- The ledger sends `with_subcategories=1` when it is on.
- The same control appears in every account's ledger, so filtering on a
  parent behaves the same everywhere.
- Changing a filter does not rewrite the address. This matches how the date
  filters behave today.

### Menus on every row

- `PotMenu`'s items are reused. Two building blocks are shared:
  - a `RowMenu` with "Open <name>" and "Transactions in <Month>"
  - `PotMenu`, which adds its pot actions above those two
- `GroupRow`, `CoveredRow` and income rows render `RowMenu` in the menu
  column. On a phone it sits in the second line, like a pot's.
- "Transactions in <Month>" uses the same link as the name.

### Phone row taps

- On a phone the row's `<li>` gets an `onClick` that opens the sheet unless
  the click came from inside a link, button or input. The name link, Filled
  and the menu keep their own behavior.
- On desktop the row isn't clickable. The menu is visible there, and a
  clickable row would fight the hover styles.

## Risks / Trade-offs

- **Habit**
  - Risk: people who click a name to edit a rule now land on Transactions.
  - Mitigation: the menu is one click, and the empty-rules headline hint now
    points at the menu.
- **The list may not equal Spent exactly**
  - Risk: tab rows stay on the tab's page, so a pot spent partly through a
    tab shows less here than its Spent.
  - Mitigation: this is rare, and it is how every ledger treats tabs today.
- **Volume**
  - Risk: All accounts without filters lists every transaction.
  - Mitigation: these links always carry a month, and there's no nav entry
    yet that opens it bare.
- **Size of `TransactionsPage`**
  - Risk: a third mode in a large file adds branches.
  - Mitigation: keep the mode checks in a few derived booleans (`isAll`,
    `canAdd`, `showAccountColumn`) instead of scattered `accountId` checks.
