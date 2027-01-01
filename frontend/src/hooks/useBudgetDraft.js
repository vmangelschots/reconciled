import { useState } from "react";
import {
  billLine,
  bufferNeedsMaximum,
  capTooLow,
  draftPayload,
  draftProblem,
  isChanged,
  startDraft,
  withBuffer,
  withKind,
} from "../lib/budgetDraft";

/**
 * The budget sheet's unsaved changes - see lib/budgetDraft. Made once per
 * opened sheet, so figures refreshing around it don't reset it.
 * - source: startDraft's argument
 * - context: { category, month, offersCondition }
 */
export function useBudgetDraft(source, context) {
  const [saved, setSaved] = useState(() => startDraft(source));
  const [draft, setDraft] = useState(saved);

  return {
    draft,
    saved,
    changed: isChanged(draft, saved, context),
    problem: draftProblem(draft, saved, context),
    // The problems shown in place, which keep Save off.
    blocked: capTooLow(draft) || bufferNeedsMaximum(draft),
    payload: () => draftPayload(draft, saved, context),
    update: (fields) => setDraft((d) => ({ ...d, ...fields })),
    changeKind: (kind) => setDraft((d) => withKind(d, saved, kind)),
    // `bills`: a Bills pot's bills as they are now, as for editBills.
    setBuffer: (on, bills) => {
      if (on && bills && !draft.editing) {
        const lines = bills.map(billLine);
        setSaved((s) => ({ ...s, lines }));
        setDraft((d) => withBuffer({ ...d, lines }, saved, on));
      } else {
        setDraft((d) => withBuffer(d, saved, on));
      }
    },
    reset: () => setDraft(saved),
    // From the bills as they are now: one may have been added or updated
    // since the sheet opened.
    editBills: (bills) => {
      const lines = bills.map(billLine);
      setSaved((s) => ({ ...s, lines }));
      setDraft((d) => ({ ...d, lines, editing: true }));
    },
  };
}
