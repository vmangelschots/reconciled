import { useState } from "react";
import { cn } from "../../lib/cn";
import { money } from "../../lib/envelopes";
import { monthName } from "../../lib/months";
import { parseAmount } from "../../lib/sums";
import { Button } from "../ui/Button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../ui/Dialog";
import { Input } from "../ui/Input";

const TO_ASSIGN = "to-assign";

const selectClass =
  "h-10 w-full rounded-md border border-border bg-surface px-2 text-sm text-ink-primary focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none";

// The amount a pick starts with, until the user types one: a pot below zero
// gets what covers it (as far as the source holds), anything else all that
// is in the source. A source at or below zero starts empty.
function startingCents(source, destination) {
  const holds = source ? Math.max(source.available_cents, 0) : null;
  if (destination && destination.available_cents < 0) {
    const hole = -destination.available_cents;
    return holds == null ? hole : Math.min(hole, holds);
  }
  return holds > 0 ? holds : null;
}

function centsText(cents) {
  return cents == null ? "" : String(cents / 100);
}

/**
 * Moves money between pots, or between a pot and To assign - see
 * openspec/specs/envelopes, "Move money between pots" and "Cover a pot
 * below zero". `mode` "move" moves out of `pot` to a picked destination;
 * "cover" moves into `pot`, below zero, from a picked source. Only a
 * Yearly source offers to lower its yearly amount.
 * onSubmit({ from, to, amountCents, lowerYearly }) with ids, null being
 * To assign.
 */
export function MoveDialog({ mode, pot, pots, toAssignCents, month, onSubmit, onClose }) {
  const cover = mode === "cover";
  const others = pots.filter((p) => p.category_id !== pot.category_id);
  const belowZero = others.filter((p) => p.available_cents < 0);
  const [pick, setPick] = useState(cover ? "" : "");
  const [amount, setAmount] = useState(cover ? centsText(-pot.available_cents) : "");
  const [typed, setTyped] = useState(false);
  const [lower, setLower] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const picked = pick === TO_ASSIGN ? null : others.find((p) => String(p.category_id) === pick);
  const source = cover ? picked : pot;
  const destination = cover ? pot : picked;
  const cents = parseAmount(amount);
  const valid = pick !== "" && cents != null && cents > 0;
  const yearlySource = source?.kind === "yearly";

  function choose(value) {
    setPick(value);
    if (typed || cover) return;
    const next = value === TO_ASSIGN ? null : others.find((p) => String(p.category_id) === value);
    setAmount(centsText(startingCents(pot, next)));
  }

  async function submit(event) {
    event.preventDefault();
    if (!valid) return;
    setSubmitting(true);
    try {
      await onSubmit({
        from: source ? source.category_id : null,
        to: destination ? destination.category_id : null,
        amountCents: cents,
        lowerYearly: yearlySource && lower,
      });
    } finally {
      setSubmitting(false);
    }
  }

  // What the source is left with, when it ends below zero.
  const sourceAfter = source && cents != null ? source.available_cents - cents : null;
  const potOption = (p) => (
    <option key={p.category_id} value={String(p.category_id)}>
      {p.label ?? p.category_name} · {money(p.available_cents)}
    </option>
  );

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-[calc(100vw-2rem)] sm:max-w-md">
        <form onSubmit={submit} className="flex flex-col gap-4" aria-label={cover ? `Cover ${pot.label}` : `Move from ${pot.label}`}>
          <DialogHeader>
            <DialogTitle>{cover ? `Cover ${pot.label}` : `Move from ${pot.label}`}</DialogTitle>
            <DialogDescription>
              {cover
                ? `${money(-pot.available_cents)} below zero in ${monthName(month)}`
                : `${money(pot.available_cents)} available in ${monthName(month)}`}
            </DialogDescription>
          </DialogHeader>
          <label className="flex flex-col gap-1.5 text-sm text-ink-secondary">
            {cover ? "From" : "To"}
            <select
              className={selectClass}
              value={pick}
              onChange={(e) => choose(e.target.value)}
              aria-label={cover ? "From" : "To"}
              autoFocus
            >
              <option value="" disabled>
                Choose…
              </option>
              <option value={TO_ASSIGN}>To assign · {money(toAssignCents)}</option>
              {!cover && belowZero.length > 0 && <optgroup label="Below zero">{belowZero.map(potOption)}</optgroup>}
              <optgroup label="All pots">{(cover ? others.filter((p) => p.available_cents > 0) : others).map(potOption)}</optgroup>
            </select>
          </label>
          <label className="flex flex-col gap-1.5 text-sm text-ink-secondary">
            Amount
            <span className="flex items-center gap-2">
              <Input
                inputMode="decimal"
                value={amount}
                onChange={(e) => {
                  setAmount(e.target.value);
                  setTyped(true);
                }}
                aria-label="Amount"
                className="w-32"
              />
              {!cover && pot.available_cents > 0 && (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-7 px-2 text-accent"
                  onClick={() => {
                    setAmount(centsText(pot.available_cents));
                    setTyped(true);
                  }}
                >
                  All {money(pot.available_cents)}
                </Button>
              )}
            </span>
            {amount !== "" && cents == null && <span className="text-xs text-critical">That isn&apos;t an amount.</span>}
            {source && sourceAfter != null && sourceAfter < 0 && (
              <span className="text-xs text-critical">
                {source.label ?? source.category_name} will be {money(sourceAfter)}.
              </span>
            )}
          </label>
          {yearlySource && (
            <div className="flex flex-col gap-1 text-sm text-ink-secondary">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={lower} onChange={(e) => setLower(e.target.checked)} />
                Lower the yearly amount by {money(cents > 0 ? cents : 0)}
              </label>
              <span className={cn("pl-6 text-xs text-ink-muted")}>
                {lower
                  ? `${source.label ?? source.category_name} becomes ${money(Math.max(0, (source.rule.full_year_cents ?? source.rule.amount_cents ?? 0) - (cents > 0 ? cents : 0)))} a year.`
                  : "Unticked, Autofill catches up over the rest of the year."}
              </span>
            </div>
          )}
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={!valid || submitting}>
              {cover ? "Cover" : "Move"}
              {valid ? ` ${money(cents)}` : ""}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
