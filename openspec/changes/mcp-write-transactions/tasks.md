# Tasks

## 1. Token access level

- [x] 1.1 Add `can_write = BooleanField(default=False)` to `AccessToken` with a migration; `AccessToken.issue` takes `can_write=False`. Verify `python manage.py makemigrations --check` is clean and a test shows a token created before the field reads as read-only.
- [x] 1.2 `TokensView.post` accepts an optional boolean `can_write` (anything else is a 400 on `can_write`), and `_token_row` returns it. Extend `mcpserver/tests_tokens.py`: default is read-only, `can_write: true` creates a read & write token, a non-boolean is refused, and the list returns each token's access.

## 2. Registry and server gate writes by token

- [x] 2.1 In `registry.py`, add `writes`, `destructive` and `idempotent` to `Tool` and emit `readOnlyHint`/`destructiveHint`/`idempotentHint` per design D2; add `max_items` to `Arg` (schema `maxItems` plus a parse error) and a `parts` kind per design D6 (schema for the object array, parser reporting `parts[i].field`). Extend `tests_format.py`/`tests_server.py` for the new kinds and hints, and check every existing tool still lists `readOnlyHint: true`.
- [x] 2.2 In `server.py`, pass the token into `_handle`: `tools/list` leaves out write tools for read-only tokens; `tools/call` on a write tool with a read-only token returns the "can only read" error result before parsing; write handlers run inside `transaction.atomic()` after `sync_loans`; `initialize` picks the read-only or read & write `instructions` text. Tests in `tests_server.py` (using a stub write tool registered in the test) cover: hidden from a read-only listing, shown to a read & write one, refused call with nothing written, a `ToolError` raised after a write rolls it back, and unchanged instructions for read-only tokens.

## 3. Shared category assignment

- [x] 3.1 Add `transactions.categorize.assign_category(txn, category, *, confirmed=True, reason="")` (unlink a transfer, set category, `manual` + empty reason when confirmed, `ai` + reason trimmed to 200 when not). Give `SplitLine` `confirmed=True`/`reason=""` and `unsplit` `confirmed`/`reason` keyword arguments that `_set_target`/`unsplit` honor. Unit tests in `tests_categorize.py`/`tests_splits.py` cover both flags, including an unconfirmed part; verify the existing `tests_split_api.py`, `tests_transfer_api.py` and `tests.py` still pass unchanged.

## 4. Write tools

- [ ] 4.1 Factor `get_transaction`'s body into `_detail(txn)` in `tools/reference.py`; verify `tests_reference.py` passes unchanged.
- [ ] 4.2 Add `tools/write.py` (imported from `tools/__init__.py`) with `add_transaction`: account id, date, amount, payee, optional notes, `category_id` xor `transfer_account_id`, `confirmed`, `reason`. Refuse unknown/other-household, archived and off-bank accounts, zero amounts and tab groups; link a transfer via `link_transfer`. Tests in a new `tests_write.py` cover each spec scenario under "Add a transaction" and that the balance from `list_accounts` changes.
- [ ] 4.3 `categorize_transactions`: `transaction_ids` (1-100, de-duplicated), exactly one of `category_id`/`transfer_account_id`, `confirmed`, `reason`. Validate every id first (unknown, value adjustment, split transaction → error naming the id), then assign or link each. Tests cover the "Categorize transactions" scenarios, a part, unlinking a transfer by setting a category, 101 ids, and an unknown third id leaving the first two unchanged.
- [ ] 4.4 `split_transaction` (transaction id, `parts`, `confirmed`, `reason`) on `save_split`, and `unsplit_transaction` (id, optional `category_id` xor `transfer_account_id`, `confirmed`, `reason`) on `unsplit`, mapping `SplitError`/`TransferError` to `ToolError` with the part number. Tests cover the "Split a transaction" and "Unsplit a transaction" scenarios, splitting a transfer, a value adjustment, and an unconfirmed part with a reason appearing in `review_groups()`.
- [ ] 4.5 Write each tool's description in the app's terms (amount signs, that unconfirmed categories go to Review, that parts are categorized by their own id, search before re-adding to avoid duplicates). Verify by reading `tools/list` output in a test snapshot of names and required args.
- [ ] 4.6 Extend the isolation tests (`mcpserver/tests_isolation.py`) so every write tool is called with a read & write token using the other household's transaction, account and category ids, asserting "doesn't exist" errors and no changes in either household; the coverage check fails if a new write tool isn't covered.

## 5. Ledger shows guesses on parts

- [ ] 5.1 In `TransactionsPage.jsx`, pass `suggestion`/`suggestionReason` to a part row's `CategoryCombobox` as for whole rows, so an unconfirmed part shows the AI guess style and picking a category confirms it. Add a test in the page's test file; verify `npm test` and `npm run lint` pass.

## 6. Settings: choose access

- [ ] 6.1 `createToken(name, canWrite)` in `api/mcpTokens.js` sends `can_write`; update `mcpTokens.test.js`.
- [ ] 6.2 In `McpAccessSection.jsx`, add a "Read only" / "Read & write" choice (read only selected) next to the name, update the intro copy (read-only tokens can't change anything; read & write tokens can also add, categorize and split transactions), show each row's access with "Read & write" as a badge that stands out, and mention the access in the fresh-token note. Component tests cover creating each kind, the badge, and that no row offers to change access. Verify `npm test`, `npm run lint` and `npm run build` pass.

## 7. End-to-end check

- [ ] 7.1 In the running app (run-reconciled skill), create a read & write token and, with an MCP client (official `mcp` Python SDK, not the user's Claude Code config), add a transaction, categorize it unconfirmed with a reason, split another, and unsplit it. Check the ledger shows them (AI guess style on the unconfirmed ones, including a part) and the Review page lists the guesses with the reason; check a read-only token sees only reading tools and is refused on a write. Run backend `python manage.py test` and the frontend checks.

## Workflow follow-up

- Work on branch `change/mcp-write-transactions`; commit the planning artifacts as `Propose mcp-write-transactions: add, categorize and split transactions over MCP`.
- At archive, update the Purpose of `openspec/specs/mcp-server/spec.md` ("no way to change anything") and `openspec/specs/access-tokens/spec.md` ("read access") by hand to mention write access, then open the PR.
