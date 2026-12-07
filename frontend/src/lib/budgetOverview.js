// The bill wording the Budgets page and the overview share - see
// specs/bill-budgets. The envelope figures are in lib/envelopes.js.
import { formatMoney, formatMoneyWhole as whole } from "./money";
import { daysBetween, formatDayMonth } from "./yearlyBudgets";

// How each bill state looks: the bill bar's segment and the sheet's chip -
// see specs/bill-budgets.
export const BILL_TONE = {
  upcoming: "neutral",
  due_soon: "reminder",
  paid: "positive",
  paid_over: "positive",
  paid_under: "positive",
  not_seen: "warning",
  missed: "critical",
};

// A bill's state as a short chip label, or null for an upcoming bill, whose
// day already says when. `through` is the day figures are given as of.
export function billLabel(bill, through) {
  switch (bill.state) {
    case "paid":
      return `Paid ${formatDayMonth(bill.paid_on)}`;
    // A difference, never "over": that word is for money really over.
    case "paid_over":
      return `+${formatMoney(bill.difference_cents)}`;
    case "paid_under":
      return `\u2212${formatMoney(-bill.difference_cents)}`;
    case "due_soon": {
      const days = daysBetween(through, bill.due_date);
      return days === 0 ? "Today" : days === 1 ? "Tomorrow" : `In ${days} days`;
    }
    case "not_seen":
      return "Not seen";
    case "missed":
      return "Missed";
    default:
      return null;
  }
}

// A missed bill in Needs attention / Needs a look.
export function billWarning(b) {
  const category = b.parent_name ? `${b.parent_name} / ${b.category_name}` : b.category_name;
  return {
    primary: `${b.name} missed`,
    secondary: `${category} · due ${formatDayMonth(b.due_date)} · ${whole(b.amount_cents)}`,
    critical: true,
  };
}

// What the sheet's "To review" lists, only for this month and the one
// before: bills paid at another amount (Update) and payments that pay no
// bill (Add as bill) - see specs/bill-budgets.
export function reviewItems(row) {
  if (!row.review) return [];
  const prices = row.bills
    .filter((b) => b.source !== "loan" && (b.state === "paid_over" || b.state === "paid_under"))
    .map((b) => ({
      kind: "price",
      key: `price-${b.id}`,
      bill: b,
      text: `${b.name} paid ${formatMoney(b.paid_cents)}, expected ${formatMoney(b.amount_cents)}`,
    }));
  const extras = (row.extras ?? []).map((p) => ({ kind: "extra", key: `extra-${p.id}`, payment: p }));
  return [...prices, ...extras];
}

