import { useState } from "react";
import { money } from "../../lib/envelopes";
import { currentMonth, monthLabel, shiftMonth } from "../../lib/months";
import { Button } from "../ui/Button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../ui/Dialog";
import { EmptyState } from "../ui/EmptyState";
import { MonthSwitcher } from "../ui/MonthSwitcher";

/**
 * Moving the start month - see openspec/specs/envelopes, "The start month".
 * It can't be cleared. Moving it later asks first: onSave(month) answers
 * null when done, or the fills that would go ({ fills_removed }), and the
 * dialog's confirm calls onSave(month, true).
 */
function StartMonthStrip({ start, onSave, onCancel }) {
  const [value, setValue] = useState(start);
  const [asking, setAsking] = useState(null);

  async function save(confirm = false) {
    const answer = await onSave(value, confirm);
    if (answer?.fills_removed) setAsking(answer.fills_removed);
    else if (answer !== false) onCancel();
  }

  const total = asking?.reduce((sum, f) => sum + f.amount_cents, 0) ?? 0;
  const pots = new Set(asking?.map((f) => f.category_id)).size;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <span className="text-sm text-ink-secondary">Envelopes start in</span>
      <MonthSwitcher month={value} onChange={setValue} short last={shiftMonth(currentMonth(), 12)} />
      <Button size="sm" onClick={() => save()} disabled={value === start}>
        Save
      </Button>
      <Button size="sm" variant="ghost" onClick={onCancel}>
        Cancel
      </Button>
      <Dialog open={asking != null} onOpenChange={(open) => !open && setAsking(null)}>
        <DialogContent className="max-w-[calc(100vw-2rem)] sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Start in {monthLabel(value)}?</DialogTitle>
            <DialogDescription>
              The fills before {monthLabel(value)} ({money(total)} over {pots} {pots === 1 ? "pot" : "pots"}) will be removed.
              Their money goes back to To assign.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAsking(null)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={() => save(true)}>
              Remove fills and move
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

// The table's last line: "Envelopes started in January 2027 · Change".
export function StartMonthLine({ start, onSave }) {
  const [editing, setEditing] = useState(false);
  return (
    <li className="px-4 py-2 text-xs text-ink-muted sm:px-5">
      {editing ? (
        <StartMonthStrip start={start} onSave={onSave} onCancel={() => setEditing(false)} />
      ) : (
        <span className="flex flex-wrap items-center gap-x-3">
          Envelopes started in {monthLabel(start)}
          <Button variant="ghost" size="sm" onClick={() => setEditing(true)}>
            Change
          </Button>
        </span>
      )}
    </li>
  );
}

// A month before the start: no headline, no table - see "Months before
// the start".
export function BeforeStart({ start, onGo, onSave }) {
  const [editing, setEditing] = useState(false);
  return (
    <EmptyState
      action={
        editing ? (
          <StartMonthStrip start={start} onSave={onSave} onCancel={() => setEditing(false)} />
        ) : (
          <span className="flex flex-wrap items-center justify-center gap-2">
            <Button variant="outline" size="sm" onClick={() => onGo(start)}>
              Go to {monthLabel(start)}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setEditing(true)}>
              Change start month
            </Button>
          </span>
        )
      }
    >
      Envelopes start in {monthLabel(start)}.
    </EmptyState>
  );
}
