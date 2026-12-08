import { apiFetch } from "./client";

// Envelopes - see openspec/specs/envelopes. Months are "YYYY-MM"; every
// write answers with the month's fresh `headline`.

// The month's pots, To assign, waiting, the verdict and what needs a look.
export function getEnvelopes(month) {
  return apiFetch(`/api/budgets/envelopes/?month=${encodeURIComponent(month)}`);
}

// Sets one pot's fill for a month.
export function setFill(categoryId, month, amountCents) {
  return apiFetch(`/api/budgets/fills/${categoryId}/${month}/`, { method: "PUT", body: { amount_cents: amountCents } });
}

// Sets the pot's fill to what its rule proposes: { amount_cents, headline }.
export function autofillPot(categoryId, month) {
  return apiFetch(`/api/budgets/fills/${categoryId}/${month}/autofill/`, { method: "POST" });
}

// Sets several fills at once - what Undo sends.
// fills: [{ category_id, month, amount_cents }]; `month` is the viewed one,
// for the headline.
export function setFills(month, fills) {
  return apiFetch("/api/budgets/fills/", { method: "PUT", body: { month, fills } });
}

// Raises every fill below its proposal: { changed: [{ category_id, month,
// before_cents, after_cents }], filled_cents, headline }.
export function fillAll(month) {
  return apiFetch("/api/budgets/fill-all/", { method: "POST", body: { month } });
}

// Moves money from one pot to another, or to To assign (to: null).
// lowerYearly also lowers a Yearly source's amount for the month's year.
export function moveMoney({ month, from, to, amountCents, lowerYearly = false }) {
  return apiFetch("/api/budgets/move/", {
    method: "POST",
    body: { month, from, to, amount_cents: amountCents, lower_yearly: lowerYearly },
  });
}

// { start_month: "YYYY-MM" | null, removed_caps, monthly, budget_money_cents,
// income_suggestions }. Before the switch-over, `startMonth` is the month the
// Income suggestions look back from (next month by default).
export function getBudgetSettings(startMonth) {
  return apiFetch(startMonth ? `/api/budgets/settings/?start_month=${startMonth}` : "/api/budgets/settings/");
}

// Moves the start month. Moving it later answers 400 with `fills_removed`
// unless `confirm` is set.
export function setBudgetStartMonth(startMonth, confirm = false) {
  return apiFetch("/api/budgets/settings/", {
    method: "PUT",
    body: { start_month: startMonth, ...(confirm && { confirm: true }) },
  });
}

// Starts envelopes: kinds maps each monthly budget's id to "top_up" or
// "add_monthly"; income lists the categories to make Income.
export function switchOver(startMonth, kinds, income = []) {
  return apiFetch("/api/budgets/switch-over/", { method: "POST", body: { start_month: startMonth, kinds, income } });
}
