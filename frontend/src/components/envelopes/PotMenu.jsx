import { cn } from "../../lib/cn";
import { money } from "../../lib/envelopes";
import { menuItem as item, RowMenu } from "./RowMenu";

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
 * when it is below its proposal, never in past months), Move…, Cover from…
 * for a pot below zero, then Open and its transactions - see
 * openspec/specs/envelopes and specs/budget-overview.
 */
export function PotMenu({ pot, month, transactionsTo, onAutofill, onMove, onCover, onOpen }) {
  const autofill =
    pot.kind !== "manual" || (pot.proposal_cents != null && pot.filled_cents < pot.proposal_cents)
      ? autofillLabel(pot)
      : null;
  return (
    <RowMenu label={pot.label} month={month} transactionsTo={transactionsTo} onOpen={onOpen}>
      {(choose) => (
        <>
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
        </>
      )}
    </RowMenu>
  );
}
