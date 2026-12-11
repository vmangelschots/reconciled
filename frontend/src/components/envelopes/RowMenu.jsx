import * as PopoverPrimitive from "@radix-ui/react-popover";
import { Ellipsis } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { monthName } from "../../lib/months";

export const menuItem =
  "flex min-h-9 w-full items-center justify-between gap-6 rounded-md px-2.5 py-1.5 text-left text-sm text-ink-primary hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none disabled:cursor-default disabled:text-ink-muted disabled:hover:bg-transparent";

/**
 * A Budgets row's ⋯ menu: the row's own actions (`children`, given
 * `choose` to close the menu first), then "Open <name>" for its budget
 * sheet and "Transactions in <Month>" - see specs/budget-overview, "Every
 * row has a menu".
 */
export function RowMenu({ label, month, transactionsTo, onOpen, children }) {
  const [open, setOpen] = useState(false);
  const choose = (fn) => () => {
    setOpen(false);
    fn();
  };
  const own = children?.(choose);
  return (
    <PopoverPrimitive.Root open={open} onOpenChange={setOpen}>
      <PopoverPrimitive.Trigger asChild>
        <button
          type="button"
          tabIndex={-1}
          aria-label={`${label} actions`}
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
          aria-label={`${label} actions`}
          className="z-50 flex min-w-56 flex-col rounded-lg border border-border bg-surface p-1 shadow-lg"
        >
          {own && (
            <>
              {own}
              <div className="my-1 border-t border-border" />
            </>
          )}
          <button type="button" role="menuitem" className={menuItem} onClick={choose(onOpen)}>
            Open {label}
          </button>
          <Link to={transactionsTo} role="menuitem" className={menuItem} onClick={() => setOpen(false)}>
            Transactions in {monthName(month)}
          </Link>
        </PopoverPrimitive.Content>
      </PopoverPrimitive.Portal>
    </PopoverPrimitive.Root>
  );
}
