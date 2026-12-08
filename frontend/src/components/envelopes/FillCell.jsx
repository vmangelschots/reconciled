import * as PopoverPrimitive from "@radix-ui/react-popover";
import { useRef, useState } from "react";
import { cn } from "../../lib/cn";
import { money } from "../../lib/envelopes";
import { formatMoney } from "../../lib/money";
import { amountText, parseAmount } from "../../lib/sums";
import { Button } from "../ui/Button";

// The other Filled cells of the table, in order, for moving between them.
function cells(from) {
  const table = from.closest("[data-envelope-table]") ?? document;
  return [...table.querySelectorAll("input[data-fill-cell]")];
}

function focusCell(from, step) {
  const list = cells(from);
  const next = list[list.indexOf(from) + step];
  if (next) {
    next.focus();
    return true;
  }
  return false;
}

/**
 * A pot's Filled for the month: always an input, so the column reads and
 * types like a spreadsheet - see openspec/specs/envelopes, "A month's
 * fill" and "Sums in a Filled cell". Enter or blur saves (Enter moves down),
 * Tab and the arrows move to the next or previous pot, Escape puts the old
 * value back. A sum such as 600+12 is worked out on save.
 *
 * - cents: the fill. onCommit(cents) saves a changed one.
 * - onInvalid(text): what was typed couldn't be read; the old value stays.
 * - toFillCents: how much is still to fill to the proposal, for the mark,
 *   with onAutofill to fill it from the mark's popover.
 */
export function FillCell({ cents, label, onCommit, onInvalid, toFillCents = 0, proposalLabel, onAutofill, pending }) {
  const [draft, setDraftState] = useState(null);
  // The draft as of now, for Enter followed by the blur it causes: the
  // second must not save again.
  const current = useRef(null);
  // Set on focus, so the click that focused doesn't undo the selection.
  const keepSelection = useRef(false);
  const setDraft = (value) => {
    current.current = value;
    setDraftState(value);
  };
  const editing = draft != null;
  // At rest it reads like the other columns; editing shows the plain amount.
  const text = editing ? draft : formatMoney(cents);

  // Saves what was typed; false when it couldn't be read.
  function commit() {
    const typed = current.current;
    if (typed == null) return true;
    const value = parseAmount(typed);
    if (value == null) {
      onInvalid?.(typed);
      setDraft(amountText(cents));
      return false;
    }
    setDraft(null);
    if (value !== cents) onCommit(value);
    return true;
  }

  function handleKeyDown(event) {
    const input = event.currentTarget;
    if (event.key === "Escape") {
      if (editing && current.current !== amountText(cents)) {
        event.preventDefault();
        setDraft(amountText(cents));
        requestAnimationFrame(() => input.select());
      } else {
        input.blur();
      }
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      if (!commit()) return;
      if (!focusCell(input, 1)) input.blur();
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (commit()) focusCell(input, event.key === "ArrowDown" ? 1 : -1);
      return;
    }
    if (event.key === "Tab") {
      if (!commit()) {
        event.preventDefault();
        return;
      }
      // Tab goes to the next pot's cell; past the last one it leaves the table.
      if (focusCell(input, event.shiftKey ? -1 : 1)) event.preventDefault();
    }
  }

  const marked = toFillCents > 0;
  return (
    <span className="relative flex items-center">
      {marked && (
        <PopoverPrimitive.Root>
          <PopoverPrimitive.Trigger asChild>
            <button
              type="button"
              tabIndex={-1}
              aria-label={`${money(toFillCents)} still to fill`}
              title={`${money(toFillCents)} still to fill`}
              data-testid="to-fill-mark"
              className="absolute left-0 z-10 flex h-full w-6 items-center justify-center"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-accent" />
            </button>
          </PopoverPrimitive.Trigger>
          <PopoverPrimitive.Portal>
            <PopoverPrimitive.Content
              align="start"
              sideOffset={4}
              className="z-50 flex flex-col gap-1 rounded-lg border border-border bg-surface p-3 text-sm shadow-lg"
            >
              <span className="font-medium text-ink-primary">{money(toFillCents)} still to fill</span>
              <span className="flex items-center gap-3 text-ink-secondary">
                {proposalLabel}
                {onAutofill && (
                  <PopoverPrimitive.Close asChild>
                    <Button size="sm" variant="outline" className="h-7" onClick={onAutofill}>
                      Autofill
                    </Button>
                  </PopoverPrimitive.Close>
                )}
              </span>
            </PopoverPrimitive.Content>
          </PopoverPrimitive.Portal>
        </PopoverPrimitive.Root>
      )}
      <input
        type="text"
        inputMode="decimal"
        enterKeyHint="next"
        autoComplete="off"
        data-fill-cell
        aria-label={`${label} filled`}
        value={text}
        onChange={(e) => setDraft(e.target.value)}
        onFocus={(e) => {
          setDraft(amountText(cents));
          e.target.select();
          keepSelection.current = true;
          const input = e.target;
          if (window.matchMedia?.("(max-width: 639px)").matches) input.scrollIntoView?.({ block: "center" });
        }}
        onMouseUp={(e) => {
          if (keepSelection.current) e.preventDefault();
          keepSelection.current = false;
        }}
        onBlur={() => {
          commit();
          current.current = null;
          setDraftState(null);
        }}
        onKeyDown={handleKeyDown}
        className={cn(
          "num h-11 w-full rounded-md bg-transparent pr-2 pl-6 text-right text-sm ring-1 ring-border transition-colors sm:h-9 sm:ring-0",
          "hover:bg-surface-2 hover:ring-1 hover:ring-border focus:bg-surface focus:ring-2 focus:ring-accent focus:outline-none",
          cents === 0 && !editing ? "text-ink-muted" : editing ? "text-ink-primary" : "text-ink-secondary",
          "hover:text-ink-primary focus:text-ink-primary",
          pending && "opacity-60",
        )}
      />
    </span>
  );
}
