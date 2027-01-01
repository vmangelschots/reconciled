# Design

## Context

See proposal.md for the motivation. What shapes the approach:

- `BudgetEditor` owns the rule's form state, its checks, its "Switch to ...?"
  dialog and its requests. Depending on the edit, one Save is already up to
  three requests (`budget/`, `limit/`, `bills/`, then a category PATCH for a new
  buffer), so a failure halfway leaves a part saved.
- `PotSettings` saves each toggle with a category PATCH. Turning on Buffer
  without a suitable rule goes through `bufferPending` / `markBuffer`, which
  remounts the editor on Save up to.
- `BillsBody` mounts a `BudgetEditor` while editing, keyed on the saved bills. It
  remounts, dropping the edits, when Add as bill changes them.
- Saving calls `onSaved`, which closes the sheet, toasts and highlights the row.
- The server refuses a rule without a maximum while `is_reserve` is set, and
  refuses `is_reserve` without such a rule, so the order of writes matters.
- `Sheet` is a Radix dialog: Escape, a tap outside and the close button all come
  through `onOpenChange`.

## Goals / Non-Goals

**Goals:**
- One place in the sheet knows what changed, whether it is valid and how to
  save it.
- One request per Save, all or nothing.

**Non-Goals:**
- Changing the existing category endpoints; the year planner, Categories page
  and Undo actions keep using them.
- A general unsaved-changes guard for the app.

## Decisions

### One endpoint saves the sheet
`PUT /api/categories/<id>/sheet/` takes only what changed:

```
{
  "month": "2026-12",
  "rule": {"kind", "amount_cents", "cap_cents", "due", "condition"},
  "limit": {"month" | null, "limit_cents", "in_effect"},
  "bills": [{"id"?, "name", "day", "amount_cents"}],
  "is_reserve": true | false,
  "counts_as_saving": true | false
}
```

It runs in one `transaction.atomic()` in this order: unmark the buffer, rule,
limit, bills, mark the buffer, counts as saving. Unmarking first and marking
last satisfies the server's buffer checks for every combination. It answers the
category like the other actions, or 400 with the same error shapes.

The bodies of `set_budget`, `set_limit` and `set_bills` move into functions that
raise an error carrying the response data. The existing actions and the new one
call them, so their checks can't drift apart. Any error rolls back the whole
save. The two flags go through `CategorySerializer`, which holds their checks
and clears the conditions of dependent pots.

*Alternative: keep the separate requests and order them in the browser.* No
backend work, but a refusal or dropped connection halfway leaves part of the
changes saved behind a form that says they aren't. That is the confusion this
change removes.

*Alternative: widen `PUT .../budget/`.* It already has three meanings depending
on what is sent; adding limits, bills and flags would make it harder to follow.

### The sheet holds the draft
A `useBudgetDraft` hook in `SheetBody` holds the rule fields, bill lines,
condition and both toggles, and derives:
- `changed`: the draft's payload compared with the saved one, in cents and ids
  rather than input text, so 400 and 400.00 are equal
- `problem`: the first failed check, with today's messages
- `payload`: only the changed parts, mapped to rule and limit by the rules now
  in `BudgetEditor.save`

`BudgetEditor` becomes the fields only, and `PotSettings` becomes two controlled
checkboxes. `markBuffer` and the remount go: turning on Buffer sets the draft's
kind to Save up to and remembers the previous kind, so turning it off restores
it. The draft's Buffer value, not the saved one, decides whether a rule needs a
maximum.

The draft is made once per opened sheet and month. Autofill or a changed
transaction category refreshes the figures around it and doesn't reset it.

*Alternative: keep state in the sections and collect it through refs or
callbacks.* Fewer lines move, but "what changed" would be spread over three
components again.

### The bar
`SheetBody` becomes a column: header, scrolling body, bar. The bar is outside
the scrolling part, so it needs no sticky positioning and can't cover the last
row. It adds the phone's safe-area inset at the bottom. Save is disabled while
saving; failed checks toast as today, and the inline hints stay. Enter in a
field saves, through one form around the sheet's fields. The "Add as bill" name
form is not nested in it, since To review is hidden while bills are edited and
sits outside the form.

While bills are edited without changes the bar shows with Save disabled, so
Cancel is always the way back to the list.

### Questions before saving and before discarding
Save collects the questions that apply - the rule switch's dropped amounts,
the fills lost by making it Income, and the pots depending on an unmarked
buffer - and asks them in one dialog. Its button keeps the specific word when
there is one question ("Unmark", "Switch") and is "Save" when there are more.
If looking up the dependents fails, Save stops with the error. Today that
failure is ignored and the buffer is unmarked without asking.

Closing and in-sheet links go through one `leave(action)` function. It runs the
action at once without changes, else keeps it and opens the discard dialog.

### Toasts
With only Buffer or Counts as saving changed, the toast keeps today's specific
sentence, also when Buffer comes with a new rule. Any other combination says
"<name> is updated.", and a rule on its own keeps "Pot updated.".

## Risks / Trade-offs

- [Moving three endpoints' logic could change their behaviour] → Move it
  without edits in its own commit, with the existing backend tests unchanged
  and passing before the new endpoint is added.
- [Ticking a toggle now takes a second step] → The bar appears at once next to
  the change, and closing asks before anything is lost.
- [Unmarking a buffer and switching its rule together was impossible and now
  works] → The write order makes it valid, and a test covers it.
- [Edit bills replaces the month's list, so a bill added meanwhile would be
  dropped] → To review is hidden while bills are edited.
- [The on-screen keyboard can cover a bottom bar on phones] → Check at a reduced
  viewport height; the sheet's height follows the visible viewport.
