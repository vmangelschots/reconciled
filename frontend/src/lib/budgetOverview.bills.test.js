import { describe, expect, it } from "vitest";
import { billLabel, billWarning, reviewItems } from "./budgetOverview";
import { formatMoney, formatMoneyWhole as whole } from "./money";
import { formatDayMonth } from "./yearlyBudgets";

function bill(id, name, day, cents, state, extra = {}) {
  return {
    id, name, day, due_date: `2026-11-${String(day).padStart(2, "0")}`, amount_cents: cents, state,
    paid_on: null, paid_cents: null, difference_cents: null, source: "manual", ...extra,
  };
}

function streaming(bills, fields = {}) {
  const limit = bills.reduce((sum, b) => sum + b.amount_cents, 0);
  const spent = fields.spent_cents ?? bills.filter((b) => b.paid_on).reduce((sum, b) => sum + b.paid_cents, 0);
  return {
    category_id: 7, category_name: "Streaming", parent_id: null, kind: "bills", limit_cents: limit, spent_cents: spent,
    remaining_cents: limit - spent, over_limit: spent > limit, covers_subcategories: false, covered_by_parent: false,
    caps_cents: null, group_spent_cents: null, overridden: false, bills,
    paid_count: bills.filter((b) => b.paid_on).length,
    due_to_date_cents: 0,
    unpaid_cents: bills.filter((b) => !b.paid_on).reduce((sum, b) => sum + b.amount_cents, 0),
    ...fields,
  };
}

const paid = (on, cents) => ({ paid_on: on, paid_cents: cents });

describe("bill labels", () => {
  const through = "2026-11-19";
  it("says paid on its date, over by how much, or when it's due", () => {
    expect(billLabel(bill(1, "Netflix", 5, 1799, "paid", paid("2026-11-05", 1799)), through)).toBe(`Paid ${formatDayMonth("2026-11-05")}`);
    expect(billLabel(bill(1, "Netflix", 5, 1799, "paid_over", { difference_cents: 200 }), through)).toBe(`+${formatMoney(200)}`);
    expect(billLabel(bill(1, "Netflix", 5, 1799, "paid_under", { difference_cents: -200 }), through)).toBe(`\u2212${formatMoney(200)}`);
    expect(billLabel(bill(3, "Spotify", 21, 1099, "due_soon"), through)).toBe("In 2 days");
    expect(billLabel(bill(3, "Spotify", 19, 1099, "due_soon"), through)).toBe("Today");
    expect(billLabel(bill(3, "Spotify", 21, 1099, "not_seen"), through)).toBe("Not seen");
    expect(billLabel(bill(3, "Spotify", 21, 1099, "missed"), through)).toBe("Missed");
    expect(billLabel(bill(3, "Spotify", 28, 1099, "upcoming"), through)).toBeNull();
  });
});

describe("bill warnings", () => {
  it("Spotify missed", () => {
    const warning = billWarning({ name: "Spotify", category_name: "Streaming", parent_name: null, due_date: "2026-11-21", amount_cents: 1099 });
    expect(warning).toEqual({
      primary: "Spotify missed",
      secondary: `Streaming · due ${formatDayMonth("2026-11-21")} · ${whole(1099)}`,
      critical: true,
    });
  });

});

describe("review items", () => {
  const rows = (fields) => streaming([
    bill(1, "Netflix", 5, 1799, "paid_over", { paid_on: "2026-11-05", paid_cents: 1999, difference_cents: 200 }),
    bill(2, "Disney+", 8, 1199, "paid", paid("2026-11-08", 1199)),
  ], { extras: [{ id: 91, date: "2026-11-18", payee: "PayPal", amount_cents: 799 }], review: true, ...fields });

  it("lists bills paid at another amount and payments that pay no bill", () => {
    const items = reviewItems(rows());
    expect(items.map((i) => i.kind)).toEqual(["price", "extra"]);
    expect(items[0].text).toBe(`Netflix paid ${formatMoney(1999)}, expected ${formatMoney(1799)}`);
    expect(items[1].payment.payee).toBe("PayPal");
  });

  it("is empty outside this month and the one before", () => {
    expect(reviewItems(rows({ review: false }))).toEqual([]);
  });

  it("never offers to update a loan bill", () => {
    const row = streaming([bill(1, "House A", 7, 105000, "paid_over", { source: "loan", paid_cents: 110000, difference_cents: 5000 })], { review: true, extras: [] });
    expect(reviewItems(row)).toEqual([]);
  });
});
