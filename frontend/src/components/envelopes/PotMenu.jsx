import * as PopoverPrimitive from "@radix-ui/react-popover";
import { Ellipsis } from "lucide-react";
import { useState } from "react";
import { cn } from "../../lib/cn";
import { money } from "../../lib/envelopes";

const item =
  "flex min-h-9 w-full items-center justify-between gap-6 rounded-md px-2.5 py-1.5 text-left text-sm text-ink-primary hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none disabled:cursor-default disabled:text-ink-muted disabled:hover:bg-transparent";

// The Autofill item's wording: the proposal, "filled" when the fill is
// already it, and what it lowers when the fill is above it.
function autofillLabel(pot) {
  const proposal = pot.proposal_cents;
  if (proposal == null) return null;
  if (pot.filled_cents === proposal) return { text: "Autofill · filled", amount: null, disabled: true };
  if (pot.filled_cents > proposal)
    return { text: "Autofill", amount: `${money(proposal)} (lowers by ${money(pot.filled_cents - proposal)})` };
  return { text: "Autofill", amount: money(proposal) };
}

/**
 * A pot's ⋯ menu: Autofill with its amount (for a pot without a rule only
 * when it is below its proposal, never in past months), Move…, Cover from… for a pot below zero, and Open - see
 * openspec/specs/envelopes.
 */
export function PotMenu({ pot, onAutofill, onMove, onCover, onOpen }) {
  const [open, setOpen] = useState(false);
  const autofill =
    pot.kind !== "manual" || (pot.proposal_cents != null && pot.filled_cents < pot.proposal_cents)
      ? autofillLabel(pot)
      : null;
  const choose = (fn) => () => {
    setOpen(false);
    fn();
  };
  return (
    <PopoverPrimitive.Root open={open} onOpenChange={setOpen}>
      <PopoverPrimitive.Trigger asChild>
        <button
          type="button"
          tabIndex={-1}
          aria-label={`${pot.label} actions`}
          className="flex h-11 w-10 items-center justify-center rounded-md text-ink-muted transition-opacity group-hover:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100 sm:opacity-0 hover:bg-surface-2 hover:text-ink-primary focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none sm:h-9"
        >
          <Ellipsis className="h-4 w-4" aria-hidden="true" />
        </button>
      </PopoverPrimitive.Trigger>
      <PopoverPrimitive.Portal>
        <PopoverPrimitive.Content
          align="end"
          sideOffset={4}
          role="menu"
          aria-label={`${pot.label} actions`}
          className="z-50 flex min-w-56 flex-col rounded-lg border border-border bg-surface p-1 shadow-lg"
        >
          {autofill && (
            <button type="button" role="menuitem" className={item} disabled={autofill.disabled} onClick={choose(onAutofill)}>
              <span>{autofill.text}</span>
              {autofill.amount && <span className="num text-ink-secondary">{autofill.amount}</span>}
            </button>
          )}
          <button type="button" role="menuitem" className={item} onClick={choose(onMove)}>
            Move…
          </button>
          {pot.available_cents < 0 && (
            <button type="button" role="menuitem" className={cn(item, "text-critical")} onClick={choose(onCover)}>
              <span>Cover from…</span>
              <span className="num">{money(-pot.available_cents)}</span>
            </button>
          )}
          <div className="my-1 border-t border-border" />
          <button type="button" role="menuitem" className={item} onClick={choose(onOpen)}>
            Open {pot.label}
          </button>
        </PopoverPrimitive.Content>
      </PopoverPrimitive.Portal>
    </PopoverPrimitive.Root>
  );
}
