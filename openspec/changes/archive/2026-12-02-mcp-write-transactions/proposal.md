# Proposal

## Why

The MCP endpoint lets an assistant read the budget, but anything it finds -
an uncategorized payment, a cash expense mentioned in passing, a receipt that
covered groceries and household goods - still has to be typed into the app
by hand. Letting a trusted assistant add, categorize and split transactions
turns it from a reporter into a helper, while keeping the user in control of
which tokens may write and which of the assistant's choices are final.

## What Changes

- **Write access per token.** When creating an MCP token the user chooses
  "Read only" or "Read & write". Existing tokens stay read-only. A token's
  access can't be changed later; the user creates a new one. The Settings
  section says what each kind can do, and the list shows each token's access.
- **Write tools on the MCP endpoint**, offered only to read & write tokens:
  - `add_transaction`: add a transaction to an open account with date,
    amount, payee, notes and optionally a category or a transfer account.
  - `categorize_transactions`: give one or more transactions (or split
    parts) a category, or make them transfers to another account, following
    the existing account-transfers rules.
  - `split_transaction`: split a transaction into parts, or change its
    split, each part with a category, a transfer account or nothing, under
    the existing split rules.
  - `unsplit_transaction`: undo a split, keeping a category or transfer
    target, so an assistant can correct a wrong split.
- **Confirmed or not is the assistant's call.** Tools that set a category
  take a `confirmed` flag, defaulting to unconfirmed. An unconfirmed
  category is treated as an AI guess: it shows the AI marker in the ledger
  and lands on the Review page with the assistant's short reason, and it
  doesn't teach the auto-categorizer until the user confirms it. A confirmed
  one counts as if the user set it.
- Read-only tokens behave exactly as today: they see only the read tools,
  and a write tool called anyway is refused.
- **BREAKING (spec-level):** the mcp-server requirement "Nothing can be
  changed through the endpoint" is replaced by "Only read & write tokens can
  change anything", limited to the four tools above.

Out of scope: editing or deleting transactions, creating categories,
accounts or budgets, and any write to value adjustments, loan adjustments
or covered entries.

## Capabilities

### New Capabilities

None. The write tools belong to the existing MCP capability.

### Modified Capabilities

- `mcp-server`: replaces the read-only requirement with token-gated write
  access; adds the add, categorize, split and unsplit tool requirements;
  tool listing and errors account for the token's access.
- `access-tokens`: tokens get an access level chosen at creation, shown in
  the list; the Settings warning describes write access; purpose widens from
  read access.
- `auto-categorization`: an assistant's unconfirmed category is recorded as
  an AI guess with its reason, so it shows and is reviewed like one.

## Impact

- Backend: `mcpserver` (token model + migration, registry `writes` flag,
  server passes the token to tool listing and calls, new `tools/write.py`),
  reuse of `transactions/splits.py` and `transactions/transfers.py`.
- Frontend: `McpAccessSection.jsx` and `api/mcpTokens.js` (access choice,
  badge, wording) with tests.
- API: `POST /api/mcp/tokens` accepts `can_write`; token rows return it.
- No new dependencies. Backups already exclude tokens.
