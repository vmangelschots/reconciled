// Turns a month's envelopes (GET budgets/envelopes) into what the Budgets
// page and the overview show - see openspec/specs/envelopes and
// specs/budget-overview.
import { billWarning } from "./budgetOverview";
import { formatMoney, formatMoneyWhole } from "./money";
import { monthName, monthRange } from "./months";
import { formatDayMonth } from "./yearlyBudgets";

// "€612", or "€612.50" when there are cents.
export function money(cents) {
  return cents % 100 === 0 ? formatMoneyWhole(cents) : formatMoney(cents);
}

const whole = formatMoneyWhole;

const SHORT_MONTHS = Array.from({ length: 12 }, (_, i) =>
  new Date(2025, i, 1).toLocaleString(undefined, { month: "short" }),
);

export const KIND_LABEL = {
  top_up: "Top up to",
  add_monthly: "Add each month",
  save_up: "Save up to",
  yearly: "Yearly",
  target: "By date",
  bills: "Bills",
  manual: "No rule",
  income: "Income",
};

export const KIND_HINT = {
  top_up: "Fill until the pot holds an amount",
  add_monthly: "Add the same amount every month",
  save_up: "Add each month until a maximum",
  yearly: "Spread a yearly amount over the months",
  target: "Have an amount ready by a date each year",
  bills: "Top up to this month's bills",
  manual: "Fill it yourself; Fill all covers what it spent",
  income: "Not a pot: money in goes to To assign",
};

// Top up to, Add each month and Save up to: a month's amount, with month
// exceptions.
export const MONTHLY_KINDS = new Set(["top_up", "add_monthly", "save_up"]);

// The rules a buffer can have: its goal is their maximum - see
// specs/envelopes, "Buffer pots".
export const BUFFER_KINDS = new Set(["save_up", "top_up"]);
export const YEARLY_KINDS = new Set(["yearly", "target"]);

function joined(...parts) {
  return parts.filter(Boolean).join(" · ");
}

// The bill that matters most after the paid count: a missed one, else one
// not seen yet, else the next one due.
function pressingBill(bills) {
  const missed = bills.find((b) => b.state === "missed");
  if (missed) return `${missed.name} missed`;
  const notSeen = bills.find((b) => b.state === "not_seen");
  if (notSeen) return `${notSeen.name} not seen`;
  const next = bills.find((b) => b.state === "due_soon" || b.state === "upcoming");
  return next ? `${next.name} due ${formatDayMonth(next.due_date)}` : null;
}

// What a condition does to a pot: "halved", "paused" or "N%" - see
// specs/budget-overview, "A conditioned pot's caption and label".
export function conditionWord(percent) {
  if (percent === 50) return "halved";
  if (percent === 0) return "paused";
  return `${percent}%`;
}

// "Halved" for a label.
function capitalised(word) {
  return word.charAt(0).toUpperCase() + word.slice(1);
}

// The labels beside a pot's name: "Buffer" and how far it is below its goal,
// and "Halved" while a condition holds - see specs/budget-overview, "A
// buffer's row" and "A conditioned pot's caption and label". `tone`
// "secondary" is the quieter colour.
export function potLabels(pot) {
  const labels = [];
  if (pot.reserve) {
    labels.push({ text: "Buffer", tone: "neutral" });
    if (pot.reserve.below_cents > 0) labels.push({ text: `${whole(pot.reserve.below_cents)} below goal`, tone: "secondary" });
  }
  const condition = pot.rule?.condition;
  if (condition?.holds && MONTHLY_KINDS.has(pot.kind)) {
    labels.push({ text: capitalised(conditionWord(condition.percent)), tone: "secondary" });
  }
  return labels;
}

// The rule as a short caption under the pot's name, with its full amount;
// a condition adds "halved while <buffer> is below goal".
export function ruleCaption(pot) {
  const rule = pot.rule ?? {};
  const amount = rule.amount_cents;
  const own = rule.own_month ? "this month only" : null;
  const condition =
    MONTHLY_KINDS.has(pot.kind) && rule.condition
      ? `${conditionWord(rule.condition.percent)} while ${rule.condition.reserve_name} is below goal`
      : null;
  switch (pot.kind) {
    case "manual":
      return "No rule";
    case "bills": {
      const bills = pot.bills ?? [];
      if (bills.length === 0) return "No bills yet";
      const allPaid = pot.paid_count === bills.length;
      return joined(
        allPaid ? "All paid" : `${pot.paid_count} of ${bills.length} paid`,
        !allPaid && pressingBill(bills),
        pot.available_cents < 0 && `${whole(-pot.available_cents)} over`,
      );
    }
    case "top_up":
      return amount == null ? "No amount yet" : joined(`Top up to ${money(amount)}`, own, condition);
    case "add_monthly":
      return amount == null ? "No amount yet" : joined(`Adds ${money(amount)} a month`, own, condition);
    case "save_up":
      return amount == null
        ? "No amount yet"
        : joined(`${money(amount)} a month up to ${money(rule.cap_cents ?? 0)}`, own, condition);
    case "yearly":
      if (amount == null) return "No amount this year";
      return rule.full_year_cents != null
        ? `${money(amount)} a year · of ${money(rule.full_year_cents)}`
        : `${money(amount)} a year`;
    case "target":
      if (amount == null) return "No amount this year";
      return `${money(amount)} by ${rule.due_day} ${SHORT_MONTHS[(rule.due_month ?? 12) - 1]}`;
    default:
      return "";
  }
}

/**
 * The table's rows, in category order: each top-level category, then its
 * subcategories - see specs/budget-overview, "One list of budgets" and "Rows
 * without their own budget".
 * - pot: a pot (`indent` under a group).
 * - group: a parent that groups its subcategories' pots, with their sums.
 *   Its own pot follows as "<Parent> (direct)" when it has a fill, spending
 *   or a balance.
 * - covered: a subcategory spending from its parent's pot.
 * `income` holds the Income categories, collapsed at the end.
 */
export function envelopeTable(envelopes) {
  const pots = envelopes.pots.map((p) => ({ ...p, caption: ruleCaption(p) }));
  const income = envelopes.income ?? [];
  const byName = (a, b) => a.category_name.localeCompare(b.category_name);
  const ids = new Set(pots.map((p) => p.category_id));
  const tops = pots.filter((r) => r.parent_id == null || !ids.has(r.parent_id)).sort(byName);
  const childrenOf = (id) => pots.filter((r) => r.parent_id === id).sort(byName);
  const used = (p) => p.filled_cents !== 0 || p.spent_cents !== 0 || p.available_cents !== 0 || p.carry_cents !== 0;

  const rows = [];
  for (const top of tops) {
    // A pot whose parent isn't listed reads "Parent / Sub".
    const label =
      top.parent_id != null && !ids.has(top.parent_id) && top.parent_name
        ? `${top.parent_name} / ${top.category_name}`
        : top.category_name;
    const children = childrenOf(top.category_id);
    if (!top.groups || children.length === 0) {
      rows.push({ type: "pot", key: `pot-${top.category_id}`, pot: { ...top, label }, indent: false });
      for (const spender of top.spenders ?? []) {
        rows.push({
          type: "covered",
          key: `covered-${spender.category_id}`,
          id: spender.category_id,
          name: spender.category_name,
          parentName: top.category_name,
          spentCents: spender.spent_cents,
        });
      }
      continue;
    }
    rows.push({
      type: "group",
      key: `group-${top.category_id}`,
      id: top.category_id,
      name: label,
      potIds: [top.category_id, ...children.map((c) => c.category_id)],
    });
    if (used(top)) {
      rows.push({
        type: "pot",
        key: `pot-${top.category_id}`,
        pot: { ...top, label: `${label} (direct)` },
        indent: true,
      });
    }
    for (const c of children) {
      rows.push({ type: "pot", key: `pot-${c.category_id}`, pot: { ...c, label: c.category_name }, indent: true });
    }
  }
  return {
    rows,
    income: {
      rows: [...income].sort(byName).map((r) => ({ id: r.category_id, name: r.category_name, inCents: r.in_cents })),
      count: income.length,
      inCents: income.reduce((sum, r) => sum + r.in_cents, 0),
    },
  };
}

// A group's sums, from its pots as they are now.
export function groupSums(group, potsById) {
  const pots = group.potIds.map((id) => potsById[id]).filter(Boolean);
  const sum = (field) => pots.reduce((total, p) => total + p[field], 0);
  return { filled: sum("filled_cents"), spent: sum("spent_cents"), available: sum("available_cents") };
}

// What Fill all would fill, and how many pots are below their proposal.
export function toFill(pots) {
  const below = pots.filter((p) => p.proposal_cents != null && p.filled_cents < p.proposal_cents);
  return { cents: below.reduce((sum, p) => sum + p.proposal_cents - p.filled_cents, 0), count: below.length };
}

// The shortfall: To assign below zero and every pot below zero.
export function shortfall(toAssignCents, pots) {
  return Math.max(0, -toAssignCents) + pots.reduce((sum, p) => sum + Math.max(0, -p.available_cents), 0);
}

// The verdict line under To assign.
export function verdictText(headline, pots) {
  const verdict = headline.verdict;
  if (verdict.kind === "ended") {
    return verdict.short_cents > 0
      ? { text: `Ended ${whole(verdict.short_cents)} short`, critical: true }
      : { text: "Ended with nothing short", critical: false };
  }
  const { count } = toFill(pots);
  const below = pots.filter((p) => p.available_cents < 0).length;
  const parts = [
    count > 0 && `${count} ${count === 1 ? "pot" : "pots"} to fill`,
    below > 0 && `${below} ${below === 1 ? "pot" : "pots"} below zero`,
  ].filter(Boolean);
  return { text: parts.length ? parts.join(" · ") : "All filled", critical: below > 0 && count === 0 };
}

// The muted hint under the totals, or null: at most one.
export function headlineHint({ pots, month, current, startMonth, toAssignCents, nowMonth }) {
  if (pots.every((p) => p.kind === "manual")) return "Open a category from its ⋯ menu to give it a rule.";
  if (month > nowMonth) return `Filling ${monthName(month)} early. Money you put here leaves To assign now.`;
  if (month === startMonth && pots.every((p) => p.filled_cents === 0) && current !== false)
    return "Start with Fill all, or type amounts in Filled.";
  if (toAssignCents < 0) return "Lower a fill or move money back to To assign.";
  return null;
}

// A buffer whose condition holds for pots this month: "Emergency budget
// €3,000 below goal", "Hobbies paused, Spending money halved" - see
// specs/overview, "A buffer making pots fill less needs attention".
export function bufferWarnings(attention) {
  return (attention.buffers_holding ?? []).map((b) => ({
    key: `buffer-${b.category_id}`,
    kind: "buffer",
    id: b.category_id,
    primary: `${b.category_name} ${whole(b.below_cents)} below goal`,
    secondary: b.pots.map((p) => `${p.category_name} ${conditionWord(p.percent)}`).join(", "),
  }));
}

// Needs a look / Needs attention's envelope items, in the spec's order:
// a lasting shortfall, buffers making pots fill less, pots below zero, By
// date pots still short. The Overview puts buffer money falling before the
// buffers.
export function envelopeWarnings(attention, { buffers = true } = {}) {
  const items = [];
  if (attention.shortfall) {
    items.push({
      key: "shortfall",
      kind: "shortfall",
      primary: `Short ${whole(attention.shortfall.amount_cents)} for ${attention.shortfall.months} months`,
      secondary: "To assign and pots below zero",
      critical: true,
    });
  }
  if (buffers) items.push(...bufferWarnings(attention));
  for (const p of attention.below_zero) {
    items.push({
      key: `below-${p.category_id}`,
      id: p.category_id,
      primary: `${p.category_name} ${whole(p.below_cents)} below zero`,
      secondary: "Move money in to cover it",
      critical: true,
    });
  }
  for (const p of attention.by_date) {
    const when = p.days === 0 ? "today" : p.days === 1 ? "tomorrow" : `in ${p.days} days`;
    items.push({
      key: `date-${p.category_id}`,
      id: p.category_id,
      primary: `${p.category_name} ${whole(p.short_cents)} short, due ${when}`,
      secondary: `Due ${formatDayMonth(p.due_date)}`,
      upcoming: true,
    });
  }
  return items;
}

/**
 * Applies a fill change to the loaded month at once, before the server
 * answers: the pot's Filled and Available, and To assign and the Filled
 * total. `changes` maps category ids to their new fill.
 */
export function withFills(envelopes, changes) {
  let delta = 0;
  const pots = envelopes.pots.map((p) => {
    if (!(p.category_id in changes)) return p;
    const next = changes[p.category_id];
    const d = next - p.filled_cents;
    delta += d;
    return {
      ...p,
      filled_cents: next,
      available_cents: p.available_cents + d,
      below_proposal: p.proposal_cents != null && next < p.proposal_cents,
    };
  });
  const headline = {
    ...envelopes.headline,
    to_assign_cents: envelopes.headline.to_assign_cents - delta,
    filled_cents: envelopes.headline.filled_cents + delta,
  };
  headline.shortfall_cents = shortfall(headline.to_assign_cents, pots);
  headline.fill_all_cents = toFill(pots).cents;
  return { ...envelopes, pots, headline, attention: attentionFor(envelopes.attention, pots) };
}

// Needs a look after a fill: pots below zero follow the pots, and a By date
// pot's shortfall moves with its fill, as the server words them.
function attentionFor(attention, pots) {
  if (!attention) return attention;
  const byId = Object.fromEntries(pots.map((p) => [p.category_id, p]));
  const belowZero = pots
    .filter((p) => p.available_cents < 0)
    .map((p) => ({ category_id: p.category_id, category_name: p.category_name, below_cents: -p.available_cents }))
    .sort((x, y) => y.below_cents - x.below_cents || x.category_name.localeCompare(y.category_name));
  const byDate = (attention.by_date ?? [])
    .map((item) => {
      const pot = byId[item.category_id];
      if (!pot?.rule?.amount_cents) return item;
      return { ...item, short_cents: pot.rule.amount_cents - pot.available_cents, below: pot.available_cents < 0 };
    })
    .filter((item) => !item.below && item.short_cents > 0)
    .map(({ below: _below, ...item }) => item);
  return { ...attention, below_zero: belowZero, by_date: byDate };
}

// Needs a look and Needs attention's envelope and bill warnings, in order.
export function needsALook(attention) {
  return [
    ...envelopeWarnings(attention),
    ...(attention.bills ?? []).map((b) => ({ key: `bill-${b.bill_id}`, id: b.category_id, ...billWarning(b) })),
  ];
}

/**
 * Where a Budgets row's name leads: All accounts on the viewed month,
 * filtered to what the row's Spent counts - see specs/budget-overview, "A
 * row's name opens its transactions". `subcategories` adds the category's
 * subcategories (a pot they spend from, a group, an income category).
 */
export function transactionsLink(categoryId, month, { subcategories = false } = {}) {
  const { from, to } = monthRange(month);
  const params = new URLSearchParams({ category: String(categoryId) });
  if (subcategories) params.set("subcategories", "1");
  params.set("from", from);
  params.set("to", to);
  return `/transactions/all?${params}`;
}

// A pot row's link: a top pot also lists the subcategories that spend from
// it; a pot inside a group (a subcategory's, or the parent's "(direct)"
// one) lists only its own category.
export function potTransactionsLink(row, month) {
  return transactionsLink(row.pot.category_id, month, { subcategories: !row.indent && !row.pot.groups });
}
