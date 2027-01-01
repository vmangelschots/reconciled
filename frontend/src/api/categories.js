import { apiFetch } from "./client";

export function listCategories() {
  return apiFetch("/api/categories/");
}

// isTabGroup: a top-level category whose subcategories are tabs - see
// specs/repayment-tabs.
export function createCategory(name, parent = null, isTabGroup = false) {
  return apiFetch("/api/categories/", { method: "POST", body: { name, parent, is_tab_group: isTabGroup } });
}

// data: { name?, parent?, is_tab_group? }; parent: null clears it (top-level).
export function updateCategory(id, data) {
  return apiFetch(`/api/categories/${id}/`, { method: "PATCH", body: data });
}

export function deleteCategory(id) {
  return apiFetch(`/api/categories/${id}/`, { method: "DELETE" });
}

// month: null for the category's default limit, or "YYYY-MM" to override
// that one month. With month null, in_effect ("YYYY-MM", the viewed month)
// says which default to change, since a default applies from a month on -
// see specs/budgets.
export function setCategoryLimit(id, { month, limit_cents, in_effect }) {
  return apiFetch(`/api/categories/${id}/limit/`, {
    method: "PUT",
    body: { month, limit_cents, ...(in_effect && { in_effect }) },
  });
}

// kind: "top_up" | "add_monthly" | "save_up" | "yearly" | "target" (By
// date) | "bills" | "manual". amount_cents is the monthly default or the
// yearly amount; cap_cents is Save up to's maximum; due is "MM-DD" for By
// date; bills and manual take neither. Switching kind removes the old kind's
// amounts - see specs/yearly-budgets and specs/bill-budgets. `condition`, for
// the monthly rules: { reserve_id, percent } to fill less while that buffer
// is below its goal, null to remove it, or left out to keep it.
export function setCategoryBudget(id, { kind, amount_cents, due, cap_cents, condition }) {
  return apiFetch(`/api/categories/${id}/budget/`, {
    method: "PUT",
    body: {
      kind,
      amount_cents,
      due,
      ...(cap_cents != null && { cap_cents }),
      ...(condition !== undefined && { condition }),
    },
  });
}

// Only the condition of a monthly rule, as above; the rule and its amounts
// stay - see specs/fill-rules, "A condition on a buffer".
export function setCategoryCondition(id, kind, condition) {
  return apiFetch(`/api/categories/${id}/budget/`, { method: "PUT", body: { kind, condition } });
}

// The pots that fill less while this buffer is below its goal:
// { dependents: [{ category_id, category_name }] }.
export function getReserveDependents(id) {
  return apiFetch(`/api/categories/${id}/reserve/`);
}

// What removing the rule takes away, and for making it Income its fills and
// balance: { fill_count, override_count, year_count, bill_count,
// balance_cents }.
export function getPotRemoval(id) {
  return apiFetch(`/api/categories/${id}/budget/`);
}

// Removes a pot's rule, whatever it is: it is a pot without a rule, with
// its fills and balance - see specs/budgets, "Remove a category's budget".
export function removeCategoryBudget(id) {
  return apiFetch(`/api/categories/${id}/budget/`, { method: "DELETE" });
}

// Makes a parent one pot for its subcategories, their fills joining its own.
export function combineCategory(id) {
  return apiFetch(`/api/categories/${id}/combine/`, { method: "POST" });
}

// What each pot will hold after splitting a parent: { pots: [{ category_id,
// category_name, balance_cents }] }.
export function getSplitPreview(id) {
  return apiFetch(`/api/categories/${id}/split/`);
}

// Splits a covering parent into subcategory pots.
export function splitCategory(id) {
  return apiFetch(`/api/categories/${id}/split/`, { method: "POST" });
}

// Removes one month's ("YYYY-MM") override, so it uses the default again.
export function removeCategoryLimit(id, month) {
  return apiFetch(`/api/categories/${id}/limit/?month=${encodeURIComponent(month)}`, { method: "DELETE" });
}

// Sets a Bills category's bills from `month` ("YYYY-MM", the viewed month)
// on: [{ id?, name, day, amount_cents }]. Earlier months keep what they had
// - see specs/bill-budgets.
export function setCategoryBills(id, bills, month) {
  return apiFetch(`/api/categories/${id}/bills/`, { method: "PUT", body: { month, bills } });
}

// Makes a payment that pays no bill a bill, on its day for its amount, from
// its month on.
export function addBillFromPayment(id, transaction, name) {
  return apiFetch(`/api/categories/${id}/bills/from-payment/`, { method: "POST", body: { transaction, name } });
}

// Saves a budget sheet's changes, all or none. `changes` holds only what
// changed: { month, rule: setCategoryBudget's body, limit: setCategoryLimit's,
// bills: setCategoryBills' lines (from `month` on), is_reserve,
// counts_as_saving } - see specs/budget-overview, "The budget sheet saves
// everything or nothing".
export function saveCategorySheet(id, changes) {
  return apiFetch(`/api/categories/${id}/sheet/`, { method: "PUT", body: changes });
}
