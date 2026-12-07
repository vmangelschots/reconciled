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
// amounts - see specs/yearly-budgets and specs/bill-budgets.
export function setCategoryBudget(id, { kind, amount_cents, due, cap_cents }) {
  return apiFetch(`/api/categories/${id}/budget/`, {
    method: "PUT",
    body: { kind, amount_cents, due, ...(cap_cents != null && { cap_cents }) },
  });
}

// What removing the pot takes away, for the dialog that asks first:
// { fill_count, override_count, balance_cents }.
export function getPotRemoval(id) {
  return apiFetch(`/api/categories/${id}/budget/`);
}

// Removes a category's budget, whatever its kind: it is monthly without a
// limit again - see specs/budgets, "Remove a category's budget".
export function removeCategoryBudget(id) {
  return apiFetch(`/api/categories/${id}/budget/`, { method: "DELETE" });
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
