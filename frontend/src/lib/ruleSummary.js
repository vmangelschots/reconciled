// What a category's saved rule holds, and what switching it would remove -
// see specs/budgets, "Switching to or from monthly drops the old amounts"
// and "Removing a budget asks first".
import { KIND_LABEL, MONTHLY_KINDS, YEARLY_KINDS, money } from "./envelopes";

export function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many}`;
}

export function listed(names) {
  return names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
}

// A pot with a fill rule: not a pot without one, not Income.
export function hasRule(category) {
  const kind = category.budget_kind ?? "manual";
  return kind !== "manual" && kind !== "income";
}

// What a category's saved rule holds, as phrases ("the €400 rule", "1
// month amount"), for saying what switching or removing deletes.
export function ruleParts(category, removing = false) {
  const kind = category.budget_kind ?? "manual";
  if (MONTHLY_KINDS.has(kind)) {
    const { default_cents: defaultCents, override_count: overrides = 0 } = category.monthly_limits ?? {};
    return [
      defaultCents != null && (removing ? `the ${money(defaultCents)} amount` : `the ${money(defaultCents)} monthly amount`),
      overrides > 0 && plural(overrides, "month amount", "month amounts"),
    ].filter(Boolean);
  }
  if (kind === "bills") {
    const count = category.bills?.length ?? 0;
    return count > 0 ? [`its ${plural(count, "bill", "bills")}`] : [];
  }
  if (YEARLY_KINDS.has(kind)) return category.yearly_history?.length ? ["its yearly amount and history"] : [];
  return [];
}

// What switching rule would remove, as a sentence, or null - see
// specs/budgets, "Switching to or from monthly drops the old amounts".
export function droppedSentence(category, kind) {
  const from = category.budget_kind ?? "manual";
  if (from === kind) return null;
  if (MONTHLY_KINDS.has(from) && MONTHLY_KINDS.has(kind)) return null;
  if (YEARLY_KINDS.has(from) && YEARLY_KINDS.has(kind)) return null;
  const parts = ruleParts(category);
  if (parts.length === 0) return null;
  return `Switching ${category.name} to ${KIND_LABEL[kind]} removes ${listed(parts)}. Its fills and balance stay.`;
}
