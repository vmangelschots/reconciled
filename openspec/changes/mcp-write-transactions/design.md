# Design

## Context

- The MCP endpoint (`backend/mcpserver/`) is a plain Django view serving
  the stateless subset of Streamable HTTP (design D1 of the archived
  `mcp-read-access` change, issue #79). `registry.py` declares each tool
  once with typed `Arg`s, which give both the JSON Schema and the argument
  checks. Every listing hard-codes `readOnlyHint: True`.
- `server.py` resolves the bearer token to an `AccessToken`, binds its
  household with `household_context`, runs `sync_loans` in its own atomic
  block, then calls the handler. The token itself isn't passed further.
- The app's write rules live in service modules, not in views:
  `transactions/splits.py` (`save_split`, `unsplit`, `SplitLine`),
  `transactions/transfers.py` (`link_transfer`, `unlink_transfer`), and the
  category-confirming logic in `TransactionSerializer.create/update`.
  `budgets/tabs.check_assignable` refuses tab groups.
- Category state is `category_confirmed` + `category_source`
  (`manual`/`history`/`ai`) + `category_reason`. The Review page and the
  ledger's guess style key off `category_confirmed=False` and the source.

## Goals / Non-Goals

**Goals:**
- Write tools that apply exactly the rules the ledger applies, by calling
  the same service functions.
- A read-only token behaves byte-for-byte as before (same tool list, same
  instructions), apart from a clearer error if it calls a write tool.
- A failed write call leaves the database untouched.

**Non-Goals:**
- Idempotency keys or undo for write calls.
- An audit trail of which changes came from an assistant beyond the
  category source/reason already recorded.
- A separate "assistant" category source with its own Review section.

## Decisions

### D1. Access is a boolean on the token, fixed at creation

`AccessToken.can_write = BooleanField(default=False)`. The migration leaves
every existing token read-only. `POST /api/mcp/tokens` accepts
`can_write` (default false) and token rows return it. There is no endpoint
to change it.

*Alternatives:* a scopes list (`["read", "write:transactions"]`) is more
flexible but nothing needs finer grain yet; it can replace the boolean
later with a data migration. Making access editable was rejected: a token
already pasted into a client config silently gaining write power is
exactly what the per-token choice is meant to prevent.

### D2. The registry knows which tools write; the server filters by token

`Tool` gets `writes: bool` and optional `destructive`/`idempotent` hints.
`listing()` emits `readOnlyHint: not writes` and, for write tools,
`destructiveHint` and `idempotentHint`:

| tool | destructive | idempotent |
|---|---|---|
| add_transaction | false | false |
| categorize_transactions | true (overwrites, may unlink a transfer) | true |
| split_transaction | true (replaces parts) | true |
| unsplit_transaction | true | false |

`server._handle` receives the token. `tools/list` leaves out write tools for
a read-only token. `tools/call` on a write tool with a read-only token
returns an `isError` tool result ("This token can only read. Create a read
& write token in Settings to make changes.") *before* parsing arguments, not
"unknown tool": the assistant learns why, the user learns what to do.
`initialize`'s `instructions` text is chosen per token: the existing
read-only text, or one that names the write tools and says to leave
categories unconfirmed unless the user asked for them to be final.

### D3. One atomic block per write call

For a write tool, the server runs the handler inside
`transaction.atomic()`. Handlers validate everything they can first (all
ids exist, are in this household, are allowed) and raise `ToolError`; a
`ToolError` or `SplitError`/`TransferError` raised mid-way rolls back the
whole call. The service functions' own `@atomic` decorators nest as
savepoints. `sync_loans` keeps running in its own block beforehand, so a
failed write doesn't undo the installment catch-up.

### D4. Call the service layer, not DRF serializers

Write handlers live in `mcpserver/tools/write.py` and call the domain
functions directly, mapping their exceptions to `ToolError`:

- **add**: look the account up with `Account.objects.visible()`, refuse
  archived and off-bank accounts, `check_assignable` the category, create
  the row, then `link_transfer` when a transfer account is given.
- **categorize**: fetch all ids from the same queryset the read tools use
  (`_ledger()`, which already excludes off-bank rows and reaches parts),
  refuse adjustments and split transactions, then per row either
  `link_transfer` or assign the category.
- **split / unsplit**: `save_split` / `unsplit`, with `SplitError.line`
  folded into the message ("part 2: ...").

Category assignment today is spread over the serializer, `splits._set_target`
and `unsplit`. A small shared helper,
`transactions.categorize.assign_category(txn, category, *, confirmed=True, reason="")`,
does "unlink if transfer, set category, set confirmed/source/reason" and is
used by the MCP tools. `SplitLine` gains `confirmed=True` and `reason=""`,
and `unsplit` gains `confirmed`/`reason` keyword arguments; their defaults
keep the app's current behavior, so the ledger API is unchanged.

*Alternative:* reuse `TransactionSerializer` for add/categorize. Rejected:
it hard-codes "confirmed", has HTTP-shaped errors, and would need request
context just to resolve the household-visible account field.

### D5. An unconfirmed assistant category is an `ai` guess

`confirmed=false` stores `category_confirmed=False`,
`category_source="ai"`, `category_reason=reason[:200]`. Confirmed stores
`manual` with an empty reason, as the ledger does.

This reuses the ledger's AI icon, the Review page's "AI guesses" section
with its reason, the confirm/correct flow, and the rule that unconfirmed
categories aren't history — with no frontend work. *Alternative:* a new
`assistant` source; it would need a new icon, a fourth Review section and
changes to `SOURCE_ORDER` for a distinction the reason text already makes.
The household's "use AI" setting is not consulted: it governs the app
calling a model provider, while here the user chose the assistant by
creating the token.

Unconfirmed parts are new (the categorizer never touches parts).
`needs_review()` doesn't exclude parts, so they reach the Review page; a
task checks the part rows in the ledger pass `suggestion` like whole rows do.

### D6. Arguments

- Ids use the existing `integer`/`integer_list` kinds; categorize caps the
  list at 100 and de-duplicates. `Arg` gets an optional `max_items`.
- Amounts use the existing `amount` kind (`"-12.40"` or `"-12.40 EUR"`).
- `split_transaction.parts` needs a new `parts` kind: an array of objects
  `{amount (required), category_id?, transfer_account_id?, notes?}`, with
  a schema and a parser that reports "parts[1].amount ..." on bad input.
- `category_id` and `transfer_account_id` are mutually exclusive in every
  tool; giving both is a `ToolError`. `add_transaction` and `unsplit` allow
  neither (uncategorized); `categorize_transactions` requires exactly one.

### D7. Return what the read tools return

Every write tool returns transactions in `get_transaction`'s shape. Its
body is factored into `_detail(txn)` in `tools/reference.py` so both use
it; `categorize_transactions` returns `{"transactions": [...]}`.

## Risks / Trade-offs

- [An assistant miscategorizes many rows] → Unconfirmed is the default, so
  its choices wait on the Review page; at most 100 rows per call; nothing
  can be deleted or edited beyond category and split.
- [Prompt injection via payee or notes text steers an assistant into
  writes] → Write access is opt-in per token and the blast radius is the
  four tools, none of which deletes data; the Settings copy says what a
  read & write token can do.
- [A client retries an add after a timeout and creates a duplicate] → No
  idempotency key (non-goal). The tool description tells the assistant to
  search before re-adding; duplicates are visible and deletable in the
  ledger.
- [Unconfirmed parts on the Review page are a new case] → Covered by a
  scenario and a task; confirming by id already works for any row.
- [Assistant guesses mix with the household's own AI guesses] → Accepted;
  the reason text tells them apart.

## Migration Plan

1. Deploy the backend with the `can_write` migration: existing tokens are
   read-only, so nothing changes for current clients.
2. Deploy the frontend with the access choice.
3. Rollback: revert the deploy; the extra column is harmless, or a reverse
   migration drops it. Rows written by assistants stay as ordinary rows.
