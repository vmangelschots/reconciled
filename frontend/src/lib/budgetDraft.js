// The budget sheet's unsaved changes: the rule's fields, the bills being
// edited, Buffer and Counts as saving, as typed - see specs/budget-overview,
// "One Save for the budget sheet". Plain functions; hooks/useBudgetDraft
// holds the state.
import { BUFFER_KINDS, MONTHLY_KINDS, YEARLY_KINDS, money } from "./envelopes";
import { defaultInEffect } from "./monthlyLimits";
import { parseAmount } from "./sums";

// What was typed as cents, NaN when it is no amount. Blank is none too:
// clearing a field isn't typing 0.
export function toCents(text) {
  return text.trim() === "" ? NaN : (parseAmount(text) ?? NaN);
}

export function centsText(cents) {
  return cents == null ? "" : String(cents / 100);
}

// The shares a pot can fill while a buffer is below its goal - see
// specs/budget-overview, "Editing a condition in the rule editor".
export const SHARES = [
  { value: "50", label: "Half" },
  { value: "25", label: "A quarter" },
  { value: "0", label: "Nothing" },
  { value: "custom", label: "Custom" },
];

function shareOf(percent) {
  return SHARES.some((s) => s.value === String(percent)) ? String(percent) : "custom";
}

let nextKey = 0;

export function billLine(bill) {
  nextKey += 1;
  return bill
    ? { key: nextKey, id: bill.id, name: bill.name, day: String(bill.day), amount: centsText(bill.amount_cents) }
    : { key: nextKey, id: null, name: "", day: "", amount: "" };
}

const isBlank = (line) => !line.name.trim() && !line.day && !line.amount;

// Why a bill line can't be saved, or null.
function billProblem(line) {
  const day = Number(line.day);
  if (!line.name.trim()) return "Give each bill a name.";
  if (!Number.isInteger(day) || day < 1 || day > 31) return "A bill's day is from 1 to 31.";
  if (!(toCents(line.amount) > 0)) return "Give each bill an amount.";
  return null;
}

function billValues(lines) {
  return lines
    .filter((line) => !isBlank(line))
    .map((line) => ({
      ...(line.id != null && { id: line.id }),
      name: line.name.trim(),
      day: Number(line.day),
      amount_cents: toCents(line.amount),
    }));
}

/**
 * The draft as it is saved now. `amountCents` and `capCents` are the viewed
 * month's amount and maximum for the monthly rules, `ownMonth` when that
 * amount is the month's own, `bills` the viewed month's own bills.
 */
export function startDraft({ category, amountCents, capCents, ownMonth, bills }) {
  const kind = category?.budget_kind ?? "manual";
  const yearly = category?.yearly;
  const condition = category?.condition;
  return {
    kind,
    amount: centsText(MONTHLY_KINDS.has(kind) ? amountCents : YEARLY_KINDS.has(kind) ? yearly?.amount_cents : null),
    cap: centsText(capCents ?? category?.monthly_limits?.cap_cents),
    // A month with its own amount is edited as that month, not the default.
    thisMonthOnly: Boolean(ownMonth) && MONTHLY_KINDS.has(kind),
    dueDay: yearly?.due ? String(Number(yearly.due.slice(3))) : "",
    dueMonth: yearly?.due?.slice(0, 2) ?? "",
    condition: condition
      ? {
          reserveId: String(condition.reserve_id),
          share: shareOf(condition.percent),
          custom: shareOf(condition.percent) === "custom" ? String(condition.percent) : "",
        }
      : null,
    lines: (bills ?? category?.bills ?? []).map(billLine),
    // Whether a Bills pot's list is turned into its editor.
    editing: false,
    isReserve: Boolean(category?.is_reserve),
    countsAsSaving: Boolean(category?.counts_as_saving),
    // The draft before Buffer switched its rule, to go back to.
    beforeBuffer: null,
  };
}

// Between the monthly rules the amount carries over; crossing to or from a
// yearly one starts from that kind's own amount.
export function withKind(draft, saved, next) {
  const group = (kind) => (MONTHLY_KINDS.has(kind) ? "monthly" : YEARLY_KINDS.has(kind) ? "yearly" : "none");
  const amount =
    group(next) === group(draft.kind)
      ? draft.amount
      : group(next) !== "none" && group(next) === group(saved.kind)
        ? saved.amount
        : "";
  const lines = next === "bills" && draft.lines.length === 0 ? [billLine()] : draft.lines;
  return { ...draft, kind: next, amount, lines };
}

// Turning on Buffer gives a pot without a maximum Save up to; turning it off
// again puts its rule back - see "Marking a buffer in the budget sheet".
export function withBuffer(draft, saved, on) {
  if (on) {
    if (BUFFER_KINDS.has(draft.kind)) return { ...draft, isReserve: true };
    return { ...withKind(draft, saved, "save_up"), isReserve: true, editing: true, beforeBuffer: draft };
  }
  const before = draft.beforeBuffer;
  if (!before) return { ...draft, isReserve: false };
  // What was changed besides the rule since then stays.
  return { ...before, isReserve: false, countsAsSaving: draft.countsAsSaving };
}

// The condition the line holds, as the API takes it, or undefined when its
// percentage isn't 0-99.
function conditionValue(line) {
  if (line == null) return null;
  const text = line.share === "custom" ? line.custom.trim() : line.share;
  if (!/^\d{1,2}$/.test(text)) return undefined;
  return { reserve_id: Number(line.reserveId), percent: Number(text) };
}

function dueValue(draft) {
  return `${draft.dueMonth}-${String(draft.dueDay).padStart(2, "0")}`;
}

// An amount to compare: its cents, or what was typed when it is none.
function typed(text) {
  const cents = toCents(text);
  return Number.isFinite(cents) ? cents : text.trim();
}

// A condition to compare, telling an unfinished percentage from none.
function typedCondition(line) {
  return line == null ? null : [line.reserveId, line.share === "custom" ? line.custom.trim() : line.share];
}

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Which parts differ from what is saved. A field its rule doesn't use
// doesn't count.
function changedParts(draft, saved, { offersCondition }) {
  const monthly = MONTHLY_KINDS.has(draft.kind);
  const yearly = YEARLY_KINDS.has(draft.kind);
  const kind = draft.kind !== saved.kind;
  return {
    kind,
    amount: (monthly || yearly) && (typed(draft.amount) !== typed(saved.amount) || (monthly && draft.thisMonthOnly !== saved.thisMonthOnly)),
    cap: draft.kind === "save_up" && typed(draft.cap) !== typed(saved.cap),
    due: draft.kind === "target" && dueValue(draft) !== dueValue(saved),
    condition: monthly && offersCondition && !same(typedCondition(draft.condition), typedCondition(saved.condition)),
    bills: draft.kind === "bills" && !same(billValues(draft.lines), billValues(saved.lines)),
    isReserve: draft.isReserve !== saved.isReserve,
    // Income has no pot and can't count as saving; switching to it clears it.
    countsAsSaving: draft.kind !== "income" && draft.countsAsSaving !== saved.countsAsSaving,
  };
}

export function isChanged(draft, saved, context) {
  return Object.values(changedParts(draft, saved, context)).some(Boolean);
}

export function capTooLow(draft) {
  const cents = toCents(draft.amount);
  const cap = toCents(draft.cap);
  return draft.kind === "save_up" && Number.isFinite(cap) && Number.isFinite(cents) && cap < cents;
}

// A buffer's goal is its rule's maximum, so it keeps Save up to or Top up to
// - see specs/envelopes, "Buffer pots".
export function bufferNeedsMaximum(draft) {
  return draft.isReserve && !BUFFER_KINDS.has(draft.kind);
}

/** Why the draft can't be saved, as a sentence, or null. */
export function draftProblem(draft, saved, context) {
  const changed = changedParts(draft, saved, context);
  if (!(changed.kind || changed.amount || changed.cap || changed.due || changed.condition || changed.bills)) return null;
  const cents = toCents(draft.amount);
  const monthly = MONTHLY_KINDS.has(draft.kind);
  if ((monthly || YEARLY_KINDS.has(draft.kind)) && (!Number.isFinite(cents) || cents < 0)) return "Give the rule an amount.";
  if (draft.kind === "save_up" && !Number.isFinite(toCents(draft.cap))) return "Save up to needs a maximum.";
  if (capTooLow(draft)) return `The maximum can't be below ${money(cents)}.`;
  if (monthly && context.offersCondition && conditionValue(draft.condition) === undefined) {
    return "Give a percentage from 0 to 99.";
  }
  if (draft.kind === "target" && (!draft.dueDay || !draft.dueMonth)) return "Pick the day and month it is due.";
  if (draft.kind === "bills") return draft.lines.filter((line) => !isBlank(line)).map(billProblem).find(Boolean) ?? null;
  return null;
}

/** What to send to saveCategorySheet: only the parts that changed. */
export function draftPayload(draft, saved, context) {
  const { category, month, offersCondition } = context;
  const changed = changedParts(draft, saved, context);
  const { kind } = draft;
  const cents = toCents(draft.amount);
  const payload = {};
  // Left out, a condition stays while the rule does.
  const condition = offersCondition ? { condition: conditionValue(draft.condition) } : {};

  if (kind === "bills") {
    if (changed.kind) payload.rule = { kind };
    if (changed.kind || changed.bills) {
      payload.month = month;
      payload.bills = billValues(draft.lines);
    }
  } else if (MONTHLY_KINDS.has(kind)) {
    const own = draft.thisMonthOnly;
    if (changed.kind || changed.cap || (kind === "save_up" && changed.amount && !own)) {
      payload.rule = {
        kind,
        // With an amount for this month only, the default stays what it was.
        amount_cents: own ? (MONTHLY_KINDS.has(saved.kind) ? (defaultInEffect(category, month) ?? cents) : cents) : cents,
        ...(kind === "save_up" && { cap_cents: toCents(draft.cap) }),
        ...condition,
      };
    } else if (changed.condition) {
      payload.rule = { kind, ...condition };
    }
    if (own && (changed.kind || changed.amount)) {
      payload.limit = { month, limit_cents: cents };
    } else if (changed.amount && !changed.kind && kind !== "save_up") {
      payload.limit = { month: null, limit_cents: cents, in_effect: month };
    }
  } else if (changed.kind || changed.amount || changed.due) {
    payload.rule = YEARLY_KINDS.has(kind)
      ? { kind, amount_cents: cents, ...(kind === "target" && { due: dueValue(draft) }) }
      : { kind };
  }
  if (changed.isReserve) payload.is_reserve = draft.isReserve;
  if (changed.countsAsSaving) payload.counts_as_saving = draft.countsAsSaving;
  return payload;
}
