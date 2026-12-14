# Proposal

Issue: #95

## Why

The Review page's category pickers only offer categories. A transaction that
is really money moving between the user's own accounts, like the monthly
move to savings, lands in "No category yet" or gets a wrong guess. The only
way to fix it is to leave Review for the ledger. The picker already handles
transfers in the ledger and the add/edit form; Review just never offers
them.

## What Changes

- **Transfer targets in Review's pickers.** The group picker and each row's
  picker list the user's other active accounts after the categories, as
  "Transfer to" for outflows and "Transfer from" for inflows, the same way
  the ledger does.
- **A group picker offers only targets that suit every row.** A group can
  hold rows from several accounts. Its picker leaves out every account a
  row of the group is in, and every loan one of those accounts pays. A
  row's own picker offers that row's targets.
- **Choosing a target resolves the rows.** Picking a target in the group
  picker marks every row of the group as a transfer, all or nothing.
  Picking it on a row marks only that row. Each row links to a matching
  transaction or gets a created counterpart, as in the ledger. The rows
  leave the page like a confirmed group does, and a failure brings them
  back with an error.
- **Counterparts leave Review too.** A linked counterpart that was waiting
  in Review (a guess or an uncategorized row in the target account) loses
  its category and leaves the page, which refreshes its groups after a
  transfer.
- **A guess does not survive becoming a transfer.** Linking a transaction
  as an external transfer (to an investment, property or loan account)
  clears an unconfirmed guessed category instead of keeping it as a guess,
  so the transaction leaves Review. This applies wherever a transfer is
  made, not only on Review. A confirmed category is still kept.

Out of scope: guessing transfers from history or AI, and MCP tools for
marking transfers in review.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `auto-categorization`: Review groups and rows can be resolved as
  transfers, with the targets a group offers and the refresh after linking.
- `account-transfers`: the Review page joins the places that offer transfer
  targets, and linking an external transfer drops an unconfirmed guess.

## Impact

- Frontend: `frontend/src/pages/ReviewPage.jsx` (pickers, accounts, the
  transfer action, refresh), `frontend/src/api/transactions.js`, and
  `ReviewPage.test.jsx`.
- Backend: review group rows carry their account id
  (`backend/transactions/categorize.py`), a bulk transfer endpoint for a
  group's rows (`backend/transactions/views.py`), and `link_transfer`
  clearing an unconfirmed guess (`backend/transactions/transfers.py`), with
  tests.
- No migrations.
