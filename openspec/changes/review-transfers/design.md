# Design

## Context

See proposal.md for why. The relevant pieces today:

- `CategoryCombobox` already renders transfer targets when given
  `transferAccounts`, `direction` and `onSelectTransfer`. The ledger
  (`TransactionsPage.jsx`) passes them. `ReviewPage.jsx` passes none.
- The ledger computes a row's targets as the active accounts from
  `useAccounts()` minus the row's own account and minus loans paid from it
  (`transferTargetsFor`).
- Review groups come from `review_groups()` in
  `backend/transactions/categorize.py`. A group lists account *names*, and
  each row carries its account name but not its id.
- `link_transfer()` in `backend/transactions/transfers.py` links one
  transaction and is exposed as `POST /api/transactions/<id>/transfer/`. It
  clears the category of a budget-to-budget transfer, so that row drops
  out of `needs_review()`. An external transfer keeps the category, even
  when that is an unconfirmed guess, so the row stays in Review.
- The API client already notifies `dataChanged` after every write, so the
  navigation's Review count reloads by itself.

## Goals / Non-Goals

**Goals:**
- Reuse the picker's existing transfer UI unchanged.
- A group's transfer is atomic on the server, like a group confirm.

**Non-Goals:**
- No change to how groups are formed or ordered.
- No transfer guessing, and no change to the picker component.

## Decisions

**1. Rows carry `account_id`.** Each review row gets `account_id` next to
`account`. The frontend works out targets from it and the active accounts
in `useAccounts()`. The alternative was the server sending each group's
targets. That duplicates the ledger's filter in a second place, and the
frontend already has the accounts and the rule.

**2. Group targets are the intersection.** A group's targets are the
active accounts minus every row's account and minus any loan whose
`loan_paid_from` is one of those accounts. This is the ledger's
`transferTargetsFor` applied to the set of row accounts. Move it to a small
shared helper (e.g. `lib/transfers.js`) so the ledger and Review use one
rule. The alternative was offering the union and skipping rows where the
target is invalid. That makes a group action half-apply, which the group
confirm never does.

**3. Bulk endpoint for groups.** Add
`POST /api/transactions/transfer-many/` with `{"ids": [...], "account": id}`.
It runs `link_transfer` for each id, oldest first, inside one database
transaction. Any `TransferError` rolls everything back and returns 400 with
the message. Rows link in order, and an already-linked match is no longer
"unlinked", so two rows of a group never claim the same counterpart. The
alternative was N parallel calls to the per-row endpoint. They can
partially fail, and parallel matching could race for one counterpart.
Single rows keep using the existing per-row endpoint.

**4. `link_transfer` clears an unconfirmed guess.** On an external
transfer, if the budget side's category is unconfirmed, clear it and reset
the guess fields (confirmed, source manual, empty reason), as `link_pair`
already does. A confirmed category is kept. The rule lives in
`link_transfer` and not in a Review-only path, so the ledger behaves the
same and Review's count can't disagree with the ledger.

**5. Reload after a transfer, keeping place.** A transfer can remove rows
from other groups (the counterpart), so after it succeeds the page fetches
`getReviewGroups()` again instead of only dropping the resolved group. The
reload keeps `expanded` for groups whose key is still present. It sends
focus to the target that `focusAfterGroup` or the row logic already chose,
found by key or id in the new list, falling back to the first group. The
leave animation still runs first, as it does today. The reload replaces
the list once the save has settled.

## Risks / Trade-offs

- [A reload replaces the list while the user is mid-way] → The reload only
  follows the user's own transfer action and keeps expansion and focus by
  key. Group keys are stable (payee, direction, category, source).
- [Clearing a guess on external transfers changes the ledger too] → This is
  intended: a guess made before the row was known to be a transfer is
  stale. Confirmed categories are untouched, so investing-with-a-category
  keeps working.
- [The intersection can be empty for a group across many accounts] → The
  picker then shows no transfer section. The rows can still be done one by
  one when expanded.
