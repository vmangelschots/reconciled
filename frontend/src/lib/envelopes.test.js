import { describe, expect, it } from "vitest";
import { pot, envelopes } from "../test/envelopes";
import {
  envelopeTable,
  envelopeWarnings,
  potTransactionsLink,
  ruleCaption,
  toFill,
  transactionsLink,
  verdictText,
  withFills,
} from "./envelopes";

describe("ruleCaption", () => {
  it.each([
    [pot(1, "Groceries", "top_up", { rule: { amount_cents: 80000 } }), "Top up to €800"],
    [pot(1, "Medical", "add_monthly", { rule: { amount_cents: 15000 } }), "Adds €150 a month"],
    [pot(1, "Energy", "save_up", { rule: { amount_cents: 30000, cap_cents: 160000 } }), "€300 a month up to €1,600"],
    [pot(1, "Clothing", "yearly", { rule: { amount_cents: 120000 } }), "€1,200 a year"],
    [pot(1, "Clothing", "yearly", { rule: { amount_cents: 30000, full_year_cents: 120000 } }), "€300 a year · of €1,200"],
    [pot(1, "Tax", "target", { rule: { amount_cents: 40000, due_month: 11, due_day: 1 } }), "€400 by 1 Nov"],
    [pot(1, "Garden", "manual"), "No rule"],
    [pot(1, "Groceries", "top_up", { rule: { amount_cents: 100000, own_month: true } }), "Top up to €1,000 · this month only"],
    [pot(1, "Groceries", "top_up", { rule: { amount_cents: 61250 } }), "Top up to €612.50"],
  ])("%#: %s", (item, caption) => expect(ruleCaption(item)).toBe(caption));

  it("ends a Bills caption with how much it is over", () => {
    const bills = [{ id: 1, name: "Netflix", state: "paid" }];
    expect(ruleCaption(pot(1, "Streaming", "bills", { bills, paid_count: 1, available_cents: -3500 }))).toBe("All paid · €35 over");
  });
});

describe("envelopeTable", () => {
  it("lists a parent's pot with the subcategories that spend from it", () => {
    const food = pot(1, "Food", "top_up", { spenders: [{ category_id: 2, category_name: "Takeout", spent_cents: 5000 }] });
    const { rows } = envelopeTable(envelopes([food]));
    expect(rows.map((r) => [r.type, r.pot?.label ?? r.name])).toEqual([
      ["pot", "Food"],
      ["covered", "Takeout"],
    ]);
  });

  it("makes a grouping parent a group, with its own pot as a direct row when it is used", () => {
    const data = {
      ...envelopes([
        pot(9, "Home", "manual", { groups: true, spent_cents: 2500, available_cents: -2500 }),
        pot(5, "Energy", "top_up", { parent_id: 9 }),
        pot(6, "Garden", "manual", { parent_id: 9 }),
        pot(10, "Gifts", "manual"),
      ]),
      income: [
        { category_id: 20, category_name: "Salary", parent_id: null, in_cents: 420000 },
        { category_id: 21, category_name: "Child benefit", parent_id: null, in_cents: 18000 },
      ],
    };
    const { rows, income } = envelopeTable(data);
    expect(rows.map((r) => [r.type, r.pot?.label ?? r.name])).toEqual([
      ["pot", "Gifts"],
      ["group", "Home"],
      ["pot", "Home (direct)"],
      ["pot", "Energy"],
      ["pot", "Garden"],
    ]);
    expect(rows[1].potIds).toEqual([9, 5, 6]);
    expect(income.rows.map((r) => r.name)).toEqual(["Child benefit", "Salary"]);
    expect(income).toMatchObject({ count: 2, inCents: 438000 });
  });

  it("leaves out an unused direct row", () => {
    const { rows } = envelopeTable(
      envelopes([pot(9, "Home", "manual", { groups: true }), pot(5, "Energy", "top_up", { parent_id: 9 })]),
    );
    expect(rows.map((r) => r.pot?.label ?? r.name)).toEqual(["Home", "Energy"]);
  });
});

describe("filling", () => {
  const data = envelopes(
    [
      pot(1, "Groceries", "top_up", { filled_cents: 0, available_cents: 0, proposal_cents: 80000, below_proposal: true }),
      pot(2, "Medical", "add_monthly", { filled_cents: 0, available_cents: -12000, proposal_cents: 15000, below_proposal: true }),
    ],
    { headline: { to_assign_cents: 50000 } },
  );

  it("moves a typed fill between the pot and To assign at once", () => {
    const next = withFills(data, { 2: 15000 });
    expect(next.pots[1]).toMatchObject({ filled_cents: 15000, available_cents: 3000, below_proposal: false });
    expect(next.headline).toMatchObject({ to_assign_cents: 35000, filled_cents: 15000, shortfall_cents: 0, fill_all_cents: 80000 });
  });

  it("keeps Needs a look in step with a fill", () => {
    const withAttention = {
      ...data,
      attention: { shortfall: null, below_zero: [{ category_id: 2, category_name: "Medical", below_cents: 12000 }], by_date: [], bills: [] },
    };
    expect(withFills(withAttention, { 2: 5000 }).attention.below_zero).toEqual([
      { category_id: 2, category_name: "Medical", below_cents: 7000 },
    ]);
    expect(withFills(withAttention, { 2: 15000 }).attention.below_zero).toEqual([]);
    expect(withFills(withAttention, { 1: 0, 2: 15000 }).attention.below_zero).toEqual([]);
  });

  it("counts what Fill all would fill and the shortfall", () => {
    expect(toFill(data.pots)).toEqual({ cents: 95000, count: 2 });
    expect(withFills(data, { 1: 100000 }).headline.shortfall_cents).toBe(50000 + 12000);
  });

  it("words the verdict", () => {
    expect(verdictText(data.headline, data.pots).text).toBe("2 pots to fill · 1 pot below zero");
    expect(verdictText({ verdict: { kind: "ended", short_cents: 15000 } }, []).text).toBe("Ended €150 short");
  });
});

describe("envelopeWarnings", () => {
  it("lists the shortfall, pots below zero and By date pots, in that order", () => {
    const items = envelopeWarnings({
      shortfall: { amount_cents: 31000, months: 2 },
      below_zero: [{ category_id: 5, category_name: "Medical", below_cents: 12000 }],
      by_date: [{ category_id: 8, category_name: "Property tax", short_cents: 8000, due_date: "2026-11-01", days: 8 }],
    });
    expect(items.map((i) => i.primary)).toEqual([
      "Short €310 for 2 months",
      "Medical €120 below zero",
      "Property tax €80 short, due in 8 days",
    ]);
  });
});

// See specs/budget-overview, "A row's name opens its transactions".
describe("transactionsLink", () => {
  const DEC = "category=5&from=2026-12-01&to=2026-12-31";

  it("filters All accounts on a category and the month", () => {
    expect(transactionsLink(5, "2026-12")).toBe(`/transactions/all?${DEC}`);
  });

  it("adds the subcategories when asked", () => {
    expect(transactionsLink(5, "2026-12", { subcategories: true })).toBe(
      "/transactions/all?category=5&subcategories=1&from=2026-12-01&to=2026-12-31",
    );
  });

  it("gives each row type what its Spent counts", () => {
    const table = envelopeTable(
      envelopes([
        pot(9, "Home", "manual", { groups: true, spent_cents: 2500 }),
        pot(5, "Energy", "top_up", { parent_id: 9 }),
        pot(1, "Food", "top_up", { spenders: [{ category_id: 2, category_name: "Restaurants", spent_cents: 100 }] }),
      ]),
    );
    const potRow = (id) => table.rows.find((r) => r.type === "pot" && r.pot.category_id === id);
    const link = (row) => decodeURIComponent(potTransactionsLink(row, "2026-12"));

    // A top pot its subcategories spend from: with them.
    expect(link(potRow(1))).toContain("category=1&subcategories=1");
    // A subcategory's own pot, and the parent's "(direct)" pot: alone.
    expect(link(potRow(5))).toContain("category=5&from");
    expect(link(potRow(9))).toContain("category=9&from");
  });
});
