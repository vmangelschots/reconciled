# Tasks

## 1. Backend: subcategories and account names in the list

- [x] 1.1 `backend/transactions/views.py`: with `with_subcategories=1` and `category`, match the category and its children (own category or a split part's), keeping the exact match without the flag
- [x] 1.2 `backend/transactions/serializers.py`: add read-only `account_name` to list rows; select the account so the list doesn't add a query per row
- [x] 1.3 Tests in `backend/transactions/tests.py`: parent with the flag lists parent and subcategory rows (and a split with a part in a subcategory), without it only the parent; a leaf with the flag; no `account` lists every account but no tab rows; `account_name` present, archived account included

## 2. All accounts ledger

- [x] 2.1 `frontend/src/App.jsx`: route `transactions/all` to `TransactionsPage` (before `:accountId`)
- [x] 2.2 `TransactionsPage`: All accounts mode (`isAll`): title "All accounts", no account fetch/redirect/`setLastOpened`, list without `account`, no add form, no Import/Set value/portfolio/schedule, no account pills; empty state "No transactions for these filters." without Import
- [x] 2.3 Account column linking to the account's ledger (desktop column between Date and Payee, muted line under the payee on a phone), using `account_name`
- [x] 2.4 Per-row account in All mode: transfer targets in the inline category picker and the adjustment/loan row rules use the row's `account`, not the page's
- [x] 2.5 Tests (`TransactionsPage.all.test.jsx`): lists rows from two accounts with their account names and links; no add form or Import; inline category change shows straight away; empty state; `/transactions` still opens the last account and opening All doesn't change it

## 3. Category filter from the address, with subcategories

- [x] 3.1 Read `category` and `subcategories=1` from the address into the filters (unknown or malformed category stays "All"), in both ledgers
- [x] 3.2 "Include subcategories" toggle next to the category filter, shown only when the chosen category has subcategories; picking a parent turns it on; the list call sends `with_subcategories=1` when on
- [x] 3.3 Tests: opened with `?category=<Food>&subcategories=1&from=&to=` shows Food, the toggle on and the dates; toggling off refetches without the flag; leaf hides the toggle; unknown category stays All; account ledger offers the toggle too

## 4. Budgets: names open transactions, menus on every row

- [x] 4.1 `frontend/src/lib/months.js`: `monthRange(month)` → first and last day; unit test
- [x] 4.2 A helper that builds a row's link (`/transactions/all?category=…&subcategories=1&from=…&to=…`) per the design's table: pot with spenders and group on, everything else off, income on when it has subcategories; unit test per row type
- [x] 4.3 `EnvelopeTable`: every row's name becomes a link to that address (same look, hover underline) for pot, group, covered and income rows
- [x] 4.4 `RowMenu` with "Open <name>" and "Transactions in <Month>"; `PotMenu` adds "Transactions in <Month>" after its actions; group, covered and income rows get `RowMenu` in the menu column (second line on a phone)
- [x] 4.5 Phone: tapping the row outside the name link, Filled and the menu opens the sheet; desktop rows stay not clickable
- [x] 4.6 The "no rules yet" headline hint, if shown, says to open a pot from its menu; otherwise leave it
- [x] 4.7 Update `BudgetsPage` tests that opened the sheet by clicking a name to use the menu; add tests: pot, pot with spenders, covered, group and indented parent pot link to the right address; each menu offers Open and Transactions; Open opens the sheet; Back returns to the same month

## 5. Check

- [x] 5.1 Frontend `npm test`, `npm run lint`, `npm run build`; backend `python manage.py test transactions budgets`
- [x] 5.2 Run the app on a copy of real data: click several pot names (incl. a parent with spenders and a group) at desktop and 390px, check the list matches the row's Spent except tab rows, the menu opens the sheet, Back keeps the month, and nothing scrolls sideways
