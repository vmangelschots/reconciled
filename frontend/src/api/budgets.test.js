import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("./client", () => ({ apiFetch: vi.fn().mockResolvedValue({}) }));

import { apiFetch } from "./client";
import {
  autofillPot,
  fillAll,
  getBudgetSettings,
  getEnvelopes,
  moveMoney,
  setBudgetStartMonth,
  setFill,
  setFills,
  switchOver,
} from "./budgets";
import { getPotRemoval } from "./categories";

describe("envelopes API", () => {
  beforeEach(() => apiFetch.mockClear());

  it("reads a month, the settings and a pot's removal", async () => {
    await getEnvelopes("2027-01");
    await getBudgetSettings();
    await getPotRemoval(9);
    expect(apiFetch.mock.calls.map((c) => c[0])).toEqual([
      "/api/budgets/envelopes/?month=2027-01",
      "/api/budgets/settings/",
      "/api/categories/9/budget/",
    ]);
  });

  it("writes fills, moves and the start month", async () => {
    await setFill(9, "2027-01", 15000);
    await autofillPot(9, "2027-01");
    await setFills("2027-01", [{ category_id: 9, month: "2027-01", amount_cents: 0 }]);
    await fillAll("2027-01");
    await moveMoney({ month: "2027-07", from: 3, to: null, amountCents: 5000 });
    await setBudgetStartMonth("2027-02", true);
    await switchOver("2027-01", { 9: "top_up" });
    expect(apiFetch.mock.calls).toEqual([
      ["/api/budgets/fills/9/2027-01/", { method: "PUT", body: { amount_cents: 15000 } }],
      ["/api/budgets/fills/9/2027-01/autofill/", { method: "POST" }],
      [
        "/api/budgets/fills/",
        { method: "PUT", body: { month: "2027-01", fills: [{ category_id: 9, month: "2027-01", amount_cents: 0 }] } },
      ],
      ["/api/budgets/fill-all/", { method: "POST", body: { month: "2027-01" } }],
      [
        "/api/budgets/move/",
        { method: "POST", body: { month: "2027-07", from: 3, to: null, amount_cents: 5000, lower_yearly: false } },
      ],
      ["/api/budgets/settings/", { method: "PUT", body: { start_month: "2027-02", confirm: true } }],
      ["/api/budgets/switch-over/", { method: "POST", body: { start_month: "2027-01", kinds: { 9: "top_up" }, income: [] } }],
    ]);
  });
});
