import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { LiquidityView } from "./LiquidityView";

// The scenarios of specs/liquidity-report.

function netWorth(fields = {}) {
  return {
    month: "2027-03",
    total_cents: 11124097,
    change_cents: 124097,
    tiers: { liquid: 30000, investments: 49000, property: 0, loans: 45097 },
    saving_cents: 60097,
    ...fields,
  };
}

function freeMonth(month, free, earmarked) {
  return { month, budget_cents: free + earmarked, earmarked_cents: earmarked, free_cents: free, waiting_cents: 0 };
}

function plan(fields = {}) {
  const months = Array.from({ length: 12 }, (_, i) => {
    const month = `2027-${String(i + 1).padStart(2, "0")}`;
    const fills = i === 2 ? 410000 : 290000;
    return { month, income_cents: 320000, fills_cents: fills, difference_cents: 320000 - fills };
  });
  return { year: 2027, has_income: true, months, heading_cents: 1500000, free_cents: 1600000, ...fields };
}

function data(fields = {}) {
  return {
    months: ["2027-01", "2027-02", "2027-03"],
    start_month: "2027-01",
    net_worth: [
      netWorth({ month: "2027-01", change_cents: null, tiers: null, saving_cents: 0, total_cents: 11000000 }),
      netWorth({ month: "2027-02", total_cents: 11000000, change_cents: 0, tiers: { liquid: 0, investments: 0, property: 0, loans: 0 }, saving_cents: 0 }),
      netWorth(),
    ],
    free: {
      start_month: "2027-01",
      months: [freeMonth("2027-01", 1600000, 600000), freeMonth("2027-02", 1605000, 540000), freeMonth("2027-03", 1610000, 480000)],
      reserves: [{ category_id: 1, name: "Buffer", goal_cents: 2000000, total_cents: 2000000, below_cents: 0, accounts: [] }],
    },
    plan: plan(),
    ...fields,
  };
}

function renderView(d = data()) {
  return render(
    <MemoryRouter>
      <LiquidityView data={d} width={600} />
    </MemoryRouter>,
  );
}

const section = (name) => screen.getByRole("region", { name });

describe("The Liquidity view", () => {
  it("Opening the view: three sections in order", () => {
    renderView();
    const titles = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(titles).toEqual(["Net worth", "Buffer money", "This year's plan"]);
  });
});

describe("Net worth", () => {
  it("A rising year: the total and its change", () => {
    renderView();
    const march = document.querySelector('[data-month="2027-03"]');
    expect(march).toHaveTextContent("€111,240.97");
    expect(march).toHaveTextContent("+€1,241");
  });

  it("Saving and paying off: where the change came from", () => {
    renderView();
    const march = document.querySelector('[data-month="2027-03"]');
    expect(march).toHaveTextContent("Liquid +€300.00");
    expect(march).toHaveTextContent("Investments +€490.00");
    expect(march).toHaveTextContent("€450.97 principal paid");
    expect(march).not.toHaveTextContent("Property");
  });

  it("Pension and mortgage into saving", () => {
    renderView();
    expect(document.querySelector('[data-month="2027-03"]')).toHaveTextContent("€600.97 into saving");
  });

  it("The latest month comes first", () => {
    renderView();
    const rows = within(screen.getByRole("list", { name: "Net worth per month" })).getAllByRole("listitem");
    expect(rows[0]).toHaveAttribute("data-month", "2027-03");
  });
});

describe("Buffer money", () => {
  it("Planned and buffer money in the table, latest month end first", () => {
    renderView();
    const rows = within(screen.getByRole("table", { name: "Buffer money per month" })).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("Mar 2027");
    expect(rows[1]).toHaveTextContent("€4,800.00");
    expect(rows[1]).toHaveTextContent("€16,100.00");
  });

  it("Buffer money holds while pots pay out", () => {
    renderView();
    const line = screen.getByText("Buffer money +€100 since January");
    expect(line).toHaveClass("text-positive");
  });

  it("Buffer money slides, in the secondary colour", () => {
    renderView(
      data({
        free: {
          start_month: "2027-01",
          months: [freeMonth("2027-01", 1600000, 600000), freeMonth("2027-03", 1450000, 600000)],
          reserves: [],
        },
      }),
    );
    const line = screen.getByText("Buffer money -€1,500 since January");
    expect(line).toHaveClass("text-ink-secondary");
    expect(line).not.toHaveClass("text-critical");
  });

  it("Before the start", () => {
    renderView(data({ months: ["2026-04", "2027-03"] }));
    expect(screen.getByText("Envelopes start in January 2027.")).toBeInTheDocument();
  });

  it("Buffer at its goal", () => {
    renderView();
    expect(within(screen.getByRole("list", { name: "Buffers" })).getByRole("listitem")).toHaveTextContent(
      "Buffer €20,000 of €20,000",
    );
  });

  it("Buffer below its goal", () => {
    const d = data();
    d.free.reserves = [{ ...d.free.reserves[0], total_cents: 1680000, below_cents: 320000 }];
    renderView(d);
    expect(within(screen.getByRole("list", { name: "Buffers" })).getByRole("listitem")).toHaveTextContent(
      "Buffer €16,800 of €20,000 · €3,200 below goal",
    );
  });
});

describe("This year's plan", () => {
  it("A month that takes more than comes in", () => {
    renderView();
    const march = document.querySelector('tr[data-month="2027-03"]');
    expect(march).toHaveTextContent("€3,200.00");
    expect(march).toHaveTextContent("€4,100.00");
    expect(march).toHaveTextContent("-€900.00");
    expect(march).toHaveAttribute("data-over", "true");
    const april = document.querySelector('tr[data-month="2027-04"]');
    expect(april).toHaveTextContent("+€300.00");
    expect(april).not.toHaveAttribute("data-over");
  });

  it("Heading down", () => {
    renderView();
    expect(screen.getByText("Buffer money heading to €15,000 by December")).toBeInTheDocument();
  });

  it("Heading up", () => {
    renderView(data({ plan: plan({ heading_cents: 1660000 }) }));
    expect(screen.getByText("Buffer money heading to €16,600 by December")).toBeInTheDocument();
  });

  it("No income lines", () => {
    const months = plan().months.map((m) => ({ ...m, income_cents: null, difference_cents: null }));
    renderView(data({ plan: plan({ has_income: false, months, heading_cents: null }) }));
    const link = screen.getByRole("link", { name: "Add your income to the 2027 plan to see if it fits" });
    expect(link).toHaveAttribute("href", "/budgets?view=year&year=2027");
    expect(within(section("This year's plan")).getAllByText("€2,900.00", { selector: "td" })).toHaveLength(11);
  });

  it("Links to the plan", () => {
    renderView();
    expect(screen.getByRole("link", { name: "Open the 2027 plan" })).toHaveAttribute("href", "/budgets?view=year&year=2027");
  });
});

describe("Liquidity before envelopes", () => {
  it("No start month", () => {
    renderView(data({ free: null, plan: null, start_month: null }));
    expect(screen.getByRole("list", { name: "Net worth per month" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Start envelopes to see your buffer money and plan" })).toHaveAttribute(
      "href",
      "/budgets",
    );
    expect(screen.queryByText("This year's plan")).toBeNull();
  });
});
