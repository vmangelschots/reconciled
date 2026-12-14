import { apiFetch } from "./client";

export function listTransactions(params = {}) {
  const query = new URLSearchParams(
    Object.fromEntries(Object.entries(params).filter(([, v]) => v !== "" && v != null)),
  ).toString();
  return apiFetch(`/api/transactions/${query ? `?${query}` : ""}`);
}

export function createTransaction(data) {
  return apiFetch("/api/transactions/", { method: "POST", body: data });
}

export function updateTransaction(id, data) {
  return apiFetch(`/api/transactions/${id}/`, { method: "PATCH", body: data });
}

export function deleteTransaction(id) {
  return apiFetch(`/api/transactions/${id}/`, { method: "DELETE" });
}

// Marks a transaction as a transfer to/from another account; the backend
// links a matching transaction there or creates one. Returns
// { transaction, counterpart }.
export function linkTransfer(id, accountId) {
  return apiFetch(`/api/transactions/${id}/transfer/`, { method: "POST", body: { account: accountId } });
}

// Marks every one of `ids` as a transfer to/from another account, all or
// none: the Review page's group transfer. Returns { linked_count }.
export function linkTransfers(ids, accountId) {
  return apiFetch("/api/transactions/transfer-many/", { method: "POST", body: { ids, account: accountId } });
}

export function unlinkTransfer(id) {
  return apiFetch(`/api/transactions/${id}/transfer/`, { method: "DELETE" });
}

// Splits a transaction into parts, or changes its split. Each part is
// { id?, amount_cents, category?, transfer_account?, notes }. Returns the
// transaction with its parts; a 400's error.data is { detail, line }.
export function saveSplit(id, parts) {
  return apiFetch(`/api/transactions/${id}/split/`, { method: "PUT", body: { parts } });
}

// Removes a split's parts, keeping `keep` ({ category } or
// { transfer_account }) or nothing. Returns the transaction.
export function unsplit(id, keep = {}) {
  return apiFetch(`/api/transactions/${id}/split/`, { method: "DELETE", body: keep });
}

// The Review page: unconfirmed guesses and uncategorized rows, grouped by
// payee, category and source. Returns { groups, uncategorized_count }.
export function getReviewGroups() {
  return apiFetch("/api/transactions/review-groups/");
}

// How many transactions the Review page asks the user to act on:
// unconfirmed guesses plus uncategorized rows. Returns { count }.
export function getReviewCount() {
  return apiFetch("/api/transactions/review-count/");
}

// Confirms the guesses among `ids`; with a category, sets that category on
// them and confirms it. Returns { confirmed_count }.
export function confirmCategories(ids, category) {
  const body = category == null ? { ids } : { ids, category };
  return apiFetch("/api/transactions/confirm-categories/", { method: "POST", body });
}

// Guesses categories from history for uncategorized transactions - all
// accounts, or just one. Returns { categorized_count, attempted_count }.
export function categorizeUncategorized(accountId) {
  const body = accountId == null ? {} : { account: accountId };
  return apiFetch("/api/transactions/categorize/", { method: "POST", body });
}
