function Toggle({ label, text, checked, onChange }) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <input
        type="checkbox"
        className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--accent)]"
        checked={checked}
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
 * principal counts instead. Both are part of the sheet's draft (`form`, see
 * useBudgetDraft) and saved with its Save.
 */
export function PotSettings({ category, isPot, form, onBuffer }) {
  if (!category?.id || category.budget_kind === "income" || category.is_tab || category.is_tab_group) return null;
  const { draft, update } = form;
  const loans = category.loans ?? [];

  return (
    <section className="flex flex-col gap-4 border-b border-border px-5 py-4" aria-label="Pot settings">
      {isPot && (
        <div className="flex flex-col gap-2">
          <Toggle
            label="Buffer"
            text="Money kept aside, not to spend. Other pots can fill less while it's below its goal."
            checked={draft.isReserve}
            onChange={onBuffer}
          />
          {draft.beforeBuffer && draft.isReserve && (
            <p className="pl-7 text-xs text-ink-secondary">
              A buffer saves up to a goal: give {category.name} its maximum in the rule above.
            </p>
          )}
        </div>
      )}
      {loans.length > 0 ? (
        <p className="text-xs text-ink-secondary">
          The principal of {loans.map((l) => l.name).join(" and ")}&apos;s installments counts as saving.
        </p>
      ) : (
        draft.kind !== "income" && (
          <Toggle
            label="Counts as saving"
            text="Money out here builds wealth rather than being spent, like pension contributions. Reports show it as saving."
            checked={draft.countsAsSaving}
            onChange={(on) => update({ countsAsSaving: on })}
          />
        )
      )}
    </section>
  );
}
