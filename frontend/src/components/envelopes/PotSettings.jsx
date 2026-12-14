import { useState } from "react";
import { getReserveDependents, updateCategory } from "../../api/categories";
import { BUFFER_KINDS } from "../../lib/envelopes";
import { Button } from "../ui/Button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../ui/Dialog";
import { useToast } from "../ui/Toast";

// "Spending money and Hobbies", "A, B and C".
function names(list) {
  return list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
}

function Toggle({ label, text, checked, disabled, onChange }) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <input
        type="checkbox"
        className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--accent)]"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="flex flex-col gap-0.5">
        <span className="text-sm font-medium text-ink-primary">{label}</span>
        <span className="text-xs text-ink-secondary">{text}</span>
      </span>
    </label>
  );
}

/**
 * A pot's Buffer and a category's Counts as saving - see
 * specs/budget-overview, "Marking a buffer in the budget sheet" and "Marking
 * a category as saving". A loan's payment category says its installments'
 * principal counts instead. On a pot without Save up to or Top up to, Buffer
 * asks the sheet's rule editor for one (`onBufferPending`); saving the rule
 * marks the pot.
 */
export function PotSettings({ category, isPot, onSaved, bufferPending = false, onBufferPending }) {
  const toast = useToast();
  const [unmarking, setUnmarking] = useState(null);
  const [busy, setBusy] = useState(false);
  if (!category?.id || category.budget_kind === "income" || category.is_tab || category.is_tab_group) return null;

  const loans = category.loans ?? [];

  async function save(data, message) {
    setBusy(true);
    try {
      await updateCategory(category.id, data);
      onSaved(category.id, false, message);
    } catch (e) {
      const errors = e.data ?? {};
      toast.error(errors.detail ?? Object.values(errors).flat()[0] ?? e.message);
    } finally {
      setBusy(false);
    }
  }

  const unmark = () => save({ is_reserve: false }, `${category.name} is no longer a buffer.`);

  function mark() {
    if (BUFFER_KINDS.has(category.budget_kind)) save({ is_reserve: true }, `${category.name} is a buffer now.`);
    else if (onBufferPending) onBufferPending(true);
    else toast.error(`Give ${category.name} a Save up to or Top up to rule first.`);
  }

  // Pots that fill less while this buffer is below its goal fill their full
  // amount again once it's unmarked: say so first - see specs/budget-overview,
  // "Unmarking a buffer that others depend on".
  async function askUnmark() {
    setBusy(true);
    let dependents = [];
    try {
      dependents = (await getReserveDependents(category.id)).dependents ?? [];
    } catch {
      dependents = [];
    } finally {
      setBusy(false);
    }
    if (dependents.length > 0) setUnmarking(dependents.map((d) => d.category_name));
    else unmark();
  }

  return (
    <section className="flex flex-col gap-4 border-b border-border px-5 py-4" aria-label="Pot settings">
      {isPot && (
        <div className="flex flex-col gap-2">
          <Toggle
            label="Buffer"
            text="Money kept aside, not to spend. Other pots can fill less while it's below its goal."
            checked={category.is_reserve || bufferPending}
            disabled={busy}
            onChange={(on) => {
              if (on) mark();
              else if (category.is_reserve) askUnmark();
              else onBufferPending?.(false);
            }}
          />
          {bufferPending && !category.is_reserve && (
            <p className="pl-7 text-xs text-ink-secondary">
              A buffer saves up to a goal: save {category.name.endsWith("s") ? `${category.name}'` : `${category.name}'s`}{" "}
              rule above with its maximum.
            </p>
          )}
        </div>
      )}
      {loans.length > 0 ? (
        <p className="text-xs text-ink-secondary">
          The principal of {loans.map((l) => l.name).join(" and ")}&apos;s installments counts as saving.
        </p>
      ) : (
        <Toggle
          label="Counts as saving"
          text="Money out here builds wealth rather than being spent, like pension contributions. Reports show it as saving."
          checked={category.counts_as_saving ?? false}
          disabled={busy}
          onChange={(on) =>
            save(
              { counts_as_saving: on },
              on ? `${category.name} counts as saving now.` : `${category.name} no longer counts as saving.`,
            )
          }
        />
      )}
      <Dialog open={unmarking != null} onOpenChange={(open) => !open && setUnmarking(null)}>
        <DialogContent className="max-w-[calc(100vw-2rem)] sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Unmark {category.name}?</DialogTitle>
            <DialogDescription>
              {names(unmarking ?? [])} will no longer fill less; {(unmarking ?? []).length === 1 ? "its" : "their"}{" "}
              condition is removed.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setUnmarking(null)}>
              Cancel
            </Button>
            <Button
              disabled={busy}
              onClick={() => {
                setUnmarking(null);
                unmark();
              }}
            >
              Unmark
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
