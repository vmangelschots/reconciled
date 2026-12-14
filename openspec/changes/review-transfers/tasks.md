# Tasks

## 1. Backend: guesses, row accounts and group transfers

- [x] 1.1 `backend/transactions/transfers.py`: in `link_transfer`, on an external transfer clear an unconfirmed category and reset the guess fields (confirmed, source manual, empty reason) as `link_pair` does; keep a confirmed category. Tests: an unconfirmed guess marked as a transfer to an investment account ends without a category and is not in `needs_review()`; a confirmed "Investing" is kept; the budget-to-budget case is unchanged
- [x] 1.2 `backend/transactions/categorize.py`: add `account_id` to each review row next to `account`. Test in `tests_review_api.py`: rows carry their account ids
- [x] 1.3 `backend/transactions/views.py`: `POST /api/transactions/transfer-many/` with `{"ids": [...], "account": id}`, linking each id oldest first via `link_transfer` in one database transaction; 400 with the message on any `TransferError`, a missing or unknown account, or a malformed id list. Tests: three rows all link (two of them to existing matches without both claiming the same one, the third with a created counterpart); one row in the target account itself → 400 and none linked; a loan paid from a row's account → 400; a linked counterpart that was uncategorized drops out of the review groups and count
- [x] 1.4 Run `python manage.py test transactions` and confirm it passes

## 2. Frontend: shared targets helper and API

- [ ] 2.1 Move the ledger's target rule to a helper (e.g. `frontend/src/lib/transfers.js`): `transferTargets(accounts, accountIds)` returns the active accounts not in `accountIds` and not a loan paid from one of them; `TransactionsPage` uses it for its rows. Unit test: one account, several accounts (intersection), the loan exclusion; the existing `TransactionsPage` tests still pass
- [ ] 2.2 `frontend/src/api/transactions.js`: `linkTransfers(ids, accountId)` for the new endpoint

## 3. Frontend: transfers on the Review page

- [ ] 3.1 `ReviewPage`: read accounts from `useAccounts()`; pass the group picker `transferAccounts` (helper over the group's row account ids), `direction={group.direction}` and `onSelectTransfer`; pass each row picker its own row's targets and handler. Test: a group across "Checking" and "Joint" offers "Savings" but neither of those; a row offers the other two; an inflow group says "Transfer from"
- [ ] 3.2 Group transfer: same leave, focus and failure handling as `resolveGroup`, calling `linkTransfers`; on success reload the groups (keeping `expanded` by key and the chosen focus target, else the first group); on failure the group comes back with the error toast. Tests: picking "Savings" on a group of 3 calls the endpoint with its ids and the group leaves; a rejection brings it back with the message
- [ ] 3.3 Row transfer: same as `resolveRow`, calling `linkTransfer` for the row, then the same reload. Test: one row of 4 marked as a transfer leaves, and the group shows 3
- [ ] 3.4 Reload removes rows from other groups: test that after a transfer, a group whose row was the counterpart (absent from the reloaded response) is gone
- [ ] 3.5 Run `npm test`, `npm run lint` and `npm run build` in `frontend/` and confirm they pass

## 4. Check in the running app

- [ ] 4.1 With the demo household (run-reconciled skill), mark a "No category yet" group and a single row as transfers from Review, at desktop and phone width; confirm the rows and any counterpart leave, the Review count drops, and the ledger shows "→ <account>"

## Workflow follow-up

- Archive the change on its branch, then open a PR with `Fixes #95`.
