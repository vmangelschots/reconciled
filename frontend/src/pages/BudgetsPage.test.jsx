import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { BudgetsPage } from "./BudgetsPage";
import { ToastProvider } from "../components/ui/Toast";
import * as budgetsApi from "../api/budgets";
import * as categoriesApi from "../api/categories";
import * as reportsApi from "../api/reports";
import { envelopes, pot } from "../test/envelopes";

vi.mock("../api/reports", () => ({ getSpendingCell: vi.fn() }));
vi.mock("../api/transactions", () => ({ updateTransaction: vi.fn(), getReviewCount: vi.fn() }));
vi.mock("../api/plans", () => ({ listPlans: vi.fn().mockResolvedValue({ drafts: [], history: [] }), createPlan: vi.fn() }));
vi.mock("../api/budgets", () => ({
  getEnvelopes: vi.fn(),
  getBudgetSettings: vi.fn(),
  setBudgetStartMonth: vi.fn(),
  setFill: vi.fn(),
  setFills: vi.fn(),
  autofillPot: vi.fn(),
  fillAll: vi.fn(),
  moveMoney: vi.fn(),
  switchOver: vi.fn(),
}));
vi.mock("../api/categories", async () => {
  const actual = await vi.importActual("../api/categories");
  return { ...actual, listCategories: vi.fn() };
});

const CATEGORIES = [
  { id: 1, name: "Groceries", parent: null, budget_kind: "top_up" },
  { id: 2, name: "Medical", parent: null, budget_kind: "add_monthly" },
  { id: 3, name: "Clothing", parent: null, budget_kind: "yearly" },
  { id: 4, name: "Car", parent: null, budget_kind: "manual" },
];

const GROCERIES = pot(1, "Groceries", "top_up", {
  rule: { amount_cents: 80000 },
  filled_cents: 61200,
  spent_cents: 70000,
  carry_cents: 18800,
  available_cents: 10000,
  proposal_cents: 61200,
});
const MEDICAL = pot(2, "Medical", "add_monthly", {
  rule: { amount_cents: 15000 },
  proposal_cents: 15000,
  below_proposal: true,
});
const CLOTHING = pot(3, "Clothing", "yearly", {
  rule: { amount_cents: 120000 },
  proposal_cents: 13300,
  below_proposal: true,
  available_cents: 42000,
  filled_this_year_cents: 60000,
});
const CAR = pot(4, "Car", "manual", { available_cents: 6000 });

const HEADLINE = {
  to_assign_cents: 124000,
  waiting_cents: 8500,
  filled_cents: 313000,
  spent_cents: 241000,
};

function month(pots = [GROCERIES, MEDICAL, CLOTHING, CAR], fields = {}) {
  return envelopes(pots, { ...fields, headline: { ...HEADLINE, ...fields.headline } });
}

function Where() {
  return <p data-testid="where">{useLocation().search}</p>;
}

// Stands in for the All accounts ledger, with the browser's Back.
function Ledger() {
  const navigate = useNavigate();
  return (
    <>
      <p data-testid="ledger">{useLocation().search}</p>
      <button type="button" onClick={() => navigate(-1)}>
        Back
      </button>
    </>
  );
}

function renderPage(path = "/budgets") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <Routes>
          <Route
            path="/budgets"
            element={
              <>
                <BudgetsPage />
                <Where />
              </>
            }
          />
          <Route path="/review" element={<p>Review page</p>} />
          <Route path="/transactions/all" element={<Ledger />} />
        </Routes>
      </ToastProvider>
    </MemoryRouter>,
  );
}

const toAssign = () => screen.getByTestId("to-assign");
const cell = (name) => screen.getByLabelText(`${name} filled`);
const row = (id) => document.querySelector(`[data-pot="${id}"]`);

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2027, 0, 14));
  categoriesApi.listCategories.mockResolvedValue(CATEGORIES);
  budgetsApi.getEnvelopes.mockImplementation(async (m) => ({ ...month(), month: m }));
  budgetsApi.setFill.mockImplementation(async (_id, _m, cents) => ({ amount_cents: cents, headline: null }));
  budgetsApi.setFills.mockResolvedValue({ headline: null });
  reportsApi.getSpendingCell.mockResolvedValue({ rows: [] });
});
afterEach(() => vi.useRealTimers());

describe("The switch-over", () => {
  const SETTINGS = {
    start_month: null,
    budget_money_cents: 1240000,
    removed_caps: [],
    monthly: [
      { category_id: 1, category_name: "Groceries", amount_cents: 80000, kind: "top_up" },
      { category_id: 2, category_name: "Medical", amount_cents: 15000, kind: "top_up" },
    ],
    income_suggestions: [
      { category_id: 20, category_name: "Salary", parent_name: null, in_cents: 5040000 },
      { category_id: 21, category_name: "Child benefit", parent_name: null, in_cents: 216000 },
    ],
  };

  beforeEach(() => {
    vi.setSystemTime(new Date(2026, 11, 6));
    budgetsApi.getEnvelopes.mockResolvedValue({ month: "2026-12", start_month: null, started: false });
    budgetsApi.getBudgetSettings.mockResolvedValue(SETTINGS);
    budgetsApi.switchOver.mockResolvedValue({ start_month: "2027-01" });
  });

  it("Switching in December", async () => {
    renderPage();
    // The first render of the file loads the page cold; give it room under a full run.
    expect(await screen.findByText("Budgets are becoming envelopes", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByText(/To assign starts with €12,400/)).toBeInTheDocument();

    await userEvent.click(within(screen.getByRole("group", { name: "Medical fills" })).getByText("Add each month"));
    await userEvent.click(screen.getByRole("button", { name: "Start envelopes in January 2027" }));

    expect(budgetsApi.switchOver).toHaveBeenCalledWith("2027-01", { 1: "top_up", 2: "add_monthly" }, [20, 21]);
    expect(await screen.findByText("Envelopes start in January 2027.")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent("?month=2027-01"));
  });

  it("Income is suggested", async () => {
    renderPage();
    const salary = await screen.findByRole("checkbox", { name: "Salary" }, { timeout: 3000 });
    expect(salary).toBeChecked();
    expect(screen.getByText("€50,400 in")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("checkbox", { name: "Child benefit" }));
    await userEvent.click(screen.getByRole("button", { name: "Start envelopes in January 2027" }));
    expect(budgetsApi.switchOver).toHaveBeenCalledWith("2027-01", { 1: "top_up", 2: "top_up" }, [20]);
  });

  it("A cap is removed", async () => {
    budgetsApi.getBudgetSettings.mockResolvedValue({
      ...SETTINGS,
      removed_caps: [{ category_id: 9, name: "Restaurant", parent_name: "Food", held: "€100.00 a month" }],
    });
    renderPage();
    expect(
      await screen.findByText("Restaurant's budget (€100.00 a month) is removed and it spends from Food."),
    ).toBeInTheDocument();
  });
});

describe("Months before the start", () => {
  it("Looking back at November", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue({ month: "2026-11", start_month: "2027-01", started: false });
    renderPage("/budgets?month=2026-11");
    expect(await screen.findByText("Envelopes start in January 2027.")).toBeInTheDocument();
    expect(screen.queryByTestId("to-assign")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Go to January 2027" }));
    expect(screen.getByTestId("where")).toHaveTextContent("?month=2027-01");
  });

  it("Moving the start later asks first", async () => {
    budgetsApi.setBudgetStartMonth
      .mockRejectedValueOnce(
        Object.assign(new Error("Fills before February 2027 will be removed."), {
          data: { fills_removed: [{ category_id: 1, category_name: "Groceries", month: "2027-01", amount_cents: 313000 }] },
        }),
      )
      .mockResolvedValueOnce({});
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Change" }));
    const strip = screen.getByText("Envelopes start in").parentElement;
    await userEvent.click(within(strip).getByRole("button", { name: "Next month" }));
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText(/€3,130 over 1 pot\) will be removed/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove fills and move" }));
    expect(budgetsApi.setBudgetStartMonth).toHaveBeenLastCalledWith("2027-02", true);
  });
});

describe("The headline", () => {
  it("Same figures as the Overview", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    expect(toAssign()).toHaveTextContent("€1,240");
    expect(screen.getByText("€1,240 to assign")).toBeInTheDocument();
    expect(screen.getByText(/€85 waiting for a category/)).toBeInTheDocument();
    expect(screen.getByText("€3,130 filled · €2,410 spent")).toBeInTheDocument();
    expect(screen.queryByText("· Today")).toBeNull();
  });

  it("Another month", async () => {
    renderPage("/budgets?month=2027-03");
    await screen.findByTestId("to-assign");
    expect(toAssign()).toHaveTextContent("€1,240");
    expect(screen.getByText("· Today")).toBeInTheDocument();
  });

  it("Short", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([{ ...MEDICAL, available_cents: -12000 }], { headline: { to_assign_cents: -20000, shortfall_cents: 32000 } }),
    );
    renderPage();
    await screen.findByTestId("to-assign");
    expect(toAssign()).toHaveTextContent("-€200");
    expect(toAssign()).toHaveClass("text-critical");
    expect(screen.getByTestId("shortfall")).toHaveTextContent("€320 short");
  });

  it("No limits yet", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(month([pot(10, "Gifts", "manual")]));
    renderPage();
    expect(await screen.findByText("Open a category from its ⋯ menu to give it a rule.")).toBeInTheDocument();
  });

  it("Money on tabs", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(month(undefined, { headline: { to_assign_cents: 50000, tabs_cents: 3000 } }));
    renderPage();
    expect(await screen.findByTestId("on-tabs")).toHaveTextContent("Includes €30 on tabs");
    expect(within(screen.getByTestId("on-tabs")).getByRole("link", { name: "Open tabs →" })).toHaveAttribute("href", "/");
  });

  it("No open tabs", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    expect(screen.queryByTestId("on-tabs")).toBeNull();
  });

  it("Pots to fill", async () => {
    renderPage();
    expect(await screen.findByRole("button", { name: "2 pots to fill" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Fill all · €283" })).toBeInTheDocument();
  });

  it("A finished month", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([GROCERIES], { headline: { verdict: { kind: "ended", short_cents: 15000 } } }),
    );
    renderPage("/budgets?month=2026-12");
    expect(await screen.findByText("Ended €150 short")).toBeInTheDocument();
  });

  it("No Fill all in a past month", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([{ ...MEDICAL, proposal_cents: null, below_proposal: false }], {
        headline: { verdict: { kind: "ended", short_cents: 0 } },
      }),
    );
    renderPage("/budgets?month=2026-12");
    await screen.findByText("Ended with nothing short");
    expect(screen.queryByRole("button", { name: /Fill all/ })).toBeNull();
    expect(screen.queryByTestId("to-fill-mark")).toBeNull();
    // Its fills can still be typed.
    expect(cell("Medical")).toBeEnabled();
  });

  it("Over and due soon", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([{ ...MEDICAL, available_cents: -12000 }, CLOTHING], {
        attention: {
          below_zero: [{ category_id: 2, category_name: "Medical", below_cents: 12000 }],
          by_date: [{ category_id: 3, category_name: "Property tax", short_cents: 8000, due_date: "2027-01-22", days: 8 }],
        },
      }),
    );
    renderPage();
    const look = await screen.findByRole("heading", { name: "Needs a look" });
    const list = look.parentElement;
    expect(within(list).getByText("Medical €120 below zero")).toBeInTheDocument();
    expect(within(list).getByText("Property tax €80 short, due in 8 days")).toBeInTheDocument();
    // Both stay in their place in the list.
    expect(row(2)).toBeInTheDocument();
  });

  it("Fill all, then Undo", async () => {
    budgetsApi.fillAll.mockResolvedValue({
      changed: [
        { category_id: 2, month: "2027-01", before_cents: 0, after_cents: 15000 },
        { category_id: 3, month: "2027-01", before_cents: 0, after_cents: 13300 },
      ],
      filled_cents: 28300,
      headline: { to_assign_cents: 95700 },
    });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Fill all · €283" }));

    expect(budgetsApi.fillAll).toHaveBeenCalledWith("2027-01");
    expect(await screen.findByText("Filled €283 across 2 pots.")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(budgetsApi.setFills).toHaveBeenCalledWith("2027-01", [
      { category_id: 2, month: "2027-01", amount_cents: 0 },
      { category_id: 3, month: "2027-01", amount_cents: 0 },
    ]);
    expect(await screen.findByText("Fill all undone.")).toBeInTheDocument();
  });
});

describe("The pot table", () => {
  it("A pot with money left", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    expect(within(row(1)).getByText("Top up to €800")).toBeInTheDocument();
    expect(cell("Groceries")).toHaveValue("€612.00");
    expect(within(row(1)).getByTestId("available")).toHaveTextContent("€100.00");
    expect(within(row(1)).getByTestId("spent")).toHaveClass("text-ink-primary");
  });

  it("Reading a row", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    expect(within(row(1)).getByTestId("available")).toHaveClass("font-semibold");
    expect(within(row(1)).getByTestId("spent")).toHaveClass("text-ink-primary");
    expect(cell("Groceries")).toHaveClass("text-ink-secondary");
  });

  it("Nothing spent yet", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    expect(within(row(3)).getByTestId("spent")).toHaveTextContent("€0.00");
    expect(within(row(3)).getByTestId("spent")).toHaveClass("text-ink-muted");
  });

  it("A pot below zero", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(month([{ ...MEDICAL, available_cents: -12000 }]));
    renderPage();
    await screen.findByTestId("to-assign");
    expect(within(row(2)).getByTestId("available")).toHaveTextContent("-€120");
    expect(within(row(2)).getByTestId("available")).toHaveClass("text-critical");
  });

  it.each([
    ["A yearly pot", CLOTHING, "€1,200 a year"],
    ["A pro-rated pot", pot(3, "Clothing", "yearly", { rule: { amount_cents: 30000, full_year_cents: 120000 } }), "€300 a year · of €1,200"],
    ["A By date pot", pot(3, "Property tax", "target", { rule: { amount_cents: 40000, due_month: 11, due_day: 1 } }), "€400 by 1 Nov"],
    ["Save up to", pot(3, "Electricity", "save_up", { rule: { amount_cents: 30000, cap_cents: 160000 } }), "€300 a month up to €1,600"],
    ["A December override", pot(3, "Groceries", "top_up", { rule: { amount_cents: 100000, own_month: true } }), "Top up to €1,000 · this month only"],
  ])("%s", async (_name, item, caption) => {
    budgetsApi.getEnvelopes.mockResolvedValue(month([item]));
    renderPage();
    await screen.findByTestId("to-assign");
    expect(within(row(3)).getByText(caption)).toBeInTheDocument();
  });

  it("A covered subcategory", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([{ ...GROCERIES, category_name: "Food", spenders: [{ category_id: 7, category_name: "Takeout", spent_cents: 5000 }] }]),
    );
    renderPage();
    const takeout = await screen.findByRole("link", { name: /Takeout/ });
    expect(takeout).toHaveTextContent("From Food");
    expect(takeout.closest("li")).toHaveTextContent("€50");
    expect(within(takeout.closest("li")).queryByRole("textbox")).toBeNull();
  });

  it("A parent that is only a group", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([
        pot(9, "Home", "manual", { groups: true }),
        pot(5, "Energy", "top_up", { parent_id: 9, filled_cents: 30000 }),
        pot(6, "Water", "top_up", { parent_id: 9, filled_cents: 4000 }),
      ]),
    );
    renderPage();
    const home = (await screen.findByText("Home")).closest("li");
    expect(home).toHaveTextContent("€340");
    expect(within(home).queryByRole("textbox")).toBeNull();
    expect(screen.queryByText("Home (direct)")).toBeNull();
  });

  it("Booked on the parent", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([
        pot(9, "Home", "manual", { groups: true, spent_cents: 2500, available_cents: -2500 }),
        pot(5, "Energy", "top_up", { parent_id: 9 }),
      ]),
    );
    renderPage();
    expect(await screen.findByText("Home (direct)")).toBeInTheDocument();
    expect(within(row(9)).getByText("No rule")).toBeInTheDocument();
    expect(within(row(9)).getByTestId("available")).toHaveTextContent("-€25");
  });

  it("A Bills subcategory", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([
        pot(9, "Home", "manual", { groups: true }),
        pot(5, "Energy", "top_up", { parent_id: 9 }),
        pot(6, "Internet", "bills", { parent_id: 9, bills: [], paid_count: 0 }),
      ]),
    );
    renderPage();
    await screen.findByText("Home");
    expect(row(5)).toBeInTheDocument();
    expect(within(row(6)).getByText("No bills yet")).toBeInTheDocument();
  });

  it("Two without a budget", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue({
      ...month([GROCERIES]),
      income: [
        { category_id: 10, category_name: "Salary", parent_id: null, in_cents: 420000 },
        { category_id: 11, category_name: "Child benefit", parent_id: null, in_cents: 18000 },
      ],
    });
    renderPage();
    const group = await screen.findByRole("button", { name: /Income \(2\)/ });
    expect(group).toHaveTextContent("€4,380.00 in");
    expect(screen.queryByRole("button", { name: /No pot/ })).toBeNull();
    await userEvent.click(group);
    expect(screen.getByRole("link", { name: /Salary/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Child benefit/ })).toBeInTheDocument();
  });

  it("Clothing not filled yet", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    expect(within(row(3)).getByLabelText("€133 still to fill")).toBeInTheDocument();
    expect(within(row(1)).queryByTestId("to-fill-mark")).toBeNull();
  });
});

describe("Filling", () => {
  it("Typing through the list", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    // Rows are in category order: Car, Clothing, Groceries, Medical.
    await userEvent.click(cell("Clothing"));
    await userEvent.keyboard("{Control>}a{/Control}133");
    // user-event moves focus on Tab by itself; the cell's own move is what counts.
    fireEvent.keyDown(cell("Clothing"), { key: "Tab" });

    await waitFor(() => expect(budgetsApi.setFill).toHaveBeenCalledWith(3, "2027-01", 13300));
    expect(cell("Groceries")).toHaveFocus();
    expect(toAssign()).toHaveTextContent("€1,107");

    await userEvent.keyboard("{Enter}");
    expect(cell("Medical")).toHaveFocus();
    await userEvent.keyboard("{Control>}a{/Control}150{Enter}");
    await waitFor(() => expect(budgetsApi.setFill).toHaveBeenCalledWith(2, "2027-01", 15000));
    // Unchanged Groceries sent nothing.
    expect(budgetsApi.setFill).toHaveBeenCalledTimes(2);
  });

  it("A sum", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(cell("Medical"));
    await userEvent.keyboard("{Control>}a{/Control}600+12{Enter}");
    expect(budgetsApi.setFill).toHaveBeenCalledWith(2, "2027-01", 61200);
    expect(cell("Medical")).toHaveValue("€612.00");
  });

  it("Dividing a year", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(cell("Medical"));
    await userEvent.keyboard("{Control>}a{/Control}1200/12{Enter}");
    expect(budgetsApi.setFill).toHaveBeenCalledWith(2, "2027-01", 10000);
  });

  it("Not a sum", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(cell("Medical"));
    await userEvent.keyboard("{Control>}a{/Control}600+{Enter}");
    expect(budgetsApi.setFill).not.toHaveBeenCalled();
    expect(cell("Medical")).toHaveValue("0");
    expect(await screen.findByText(`Couldn't read "600+" as an amount.`)).toBeInTheDocument();
  });

  it("Escape", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(cell("Medical"));
    await userEvent.keyboard("{Control>}a{/Control}999{Escape}");
    expect(cell("Medical")).toHaveValue("0");
    fireEvent.blur(cell("Medical"));
    expect(budgetsApi.setFill).not.toHaveBeenCalled();
  });

  it("A failed save puts the figures back", async () => {
    budgetsApi.setFill.mockRejectedValue(Object.assign(new Error("x"), { data: { detail: "Envelopes start in January 2027." } }));
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(cell("Medical"));
    await userEvent.keyboard("{Control>}a{/Control}150{Enter}");
    expect(await screen.findByText("Envelopes start in January 2027.")).toBeInTheDocument();
    await waitFor(() => expect(toAssign()).toHaveTextContent("€1,240"));
  });

  it("Autofill Groceries", async () => {
    budgetsApi.autofillPot.mockResolvedValue({ amount_cents: 15000, headline: { to_assign_cents: 109000 } });
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("button", { name: "Medical actions" }));
    const menu = screen.getByRole("menu");
    await userEvent.click(within(menu).getByRole("menuitem", { name: /Autofill/ }));

    expect(budgetsApi.autofillPot).toHaveBeenCalledWith(2, "2027-01");
    expect(await screen.findByText("Medical filled €150.")).toBeInTheDocument();
    expect(cell("Medical")).toHaveValue("€150.00");
    await userEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(budgetsApi.setFills).toHaveBeenCalledWith("2027-01", [{ category_id: 2, month: "2027-01", amount_cents: 0 }]);
  });

  it("Autofill says when it lowers a fill, and isn't offered for Manual", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(month([{ ...GROCERIES, filled_cents: 80000 }, CAR]));
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("button", { name: "Groceries actions" }));
    expect(screen.getByRole("menuitem", { name: /Autofill/ })).toHaveTextContent("€612 (lowers by €188)");
    await userEvent.keyboard("{Escape}");
    await userEvent.click(screen.getByRole("button", { name: "Car actions" }));
    expect(screen.queryByRole("menuitem", { name: /Autofill/ })).toBeNull();
  });
});

describe("Moving money", () => {
  async function openMove(name) {
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("button", { name: `${name} actions` }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Move…" }));
    return screen.getByRole("dialog");
  }

  beforeEach(() => budgetsApi.moveMoney.mockResolvedValue({ headline: null }));

  it("From Clothing to Car", async () => {
    const dialog = await openMove("Clothing");
    await userEvent.selectOptions(within(dialog).getByLabelText("To"), "4");
    const amount = within(dialog).getByLabelText("Amount");
    // A destination above zero starts with all the source holds.
    expect(amount).toHaveValue("420");
    await userEvent.clear(amount);
    await userEvent.type(amount, "200");
    await userEvent.click(within(dialog).getByRole("button", { name: "Move €200" }));

    expect(budgetsApi.moveMoney).toHaveBeenCalledWith({ month: "2027-01", from: 3, to: 4, amountCents: 20000, lowerYearly: false });
    expect(await screen.findByText("Moved €200 from Clothing to Car.")).toBeInTheDocument();
  });

  it("Undo a move", async () => {
    const dialog = await openMove("Clothing");
    await userEvent.selectOptions(within(dialog).getByLabelText("To"), "4");
    await userEvent.click(within(dialog).getByRole("button", { name: /^Move €/ }));
    await userEvent.click(await screen.findByRole("button", { name: "Undo" }));
    expect(budgetsApi.setFills).toHaveBeenCalledWith("2027-01", [
      { category_id: 3, month: "2027-01", amount_cents: 0 },
      { category_id: 4, month: "2027-01", amount_cents: 0 },
    ]);
  });

  it("Lowering the budget", async () => {
    budgetsApi.getEnvelopes
      .mockResolvedValueOnce(month())
      .mockResolvedValue(month([GROCERIES, MEDICAL, { ...CLOTHING, rule: { ...CLOTHING.rule, amount_cents: 100000 } }, CAR]));
    const dialog = await openMove("Clothing");
    await userEvent.selectOptions(within(dialog).getByLabelText("To"), "4");
    await userEvent.clear(within(dialog).getByLabelText("Amount"));
    await userEvent.type(within(dialog).getByLabelText("Amount"), "200");
    await userEvent.click(within(dialog).getByLabelText("Lower the yearly amount by €200"));
    await userEvent.click(within(dialog).getByRole("button", { name: "Move €200" }));

    expect(budgetsApi.moveMoney).toHaveBeenCalledWith(expect.objectContaining({ lowerYearly: true }));
    // No Undo after lowering.
    expect(await screen.findByText("Moved €200 from Clothing to Car. Clothing is now €1,000 a year.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  });

  it("Not for Top up to", async () => {
    const dialog = await openMove("Groceries");
    expect(within(dialog).queryByLabelText(/Lower the yearly amount/)).toBeNull();
  });

  it("Back to To assign", async () => {
    const dialog = await openMove("Clothing");
    await userEvent.selectOptions(within(dialog).getByLabelText("To"), "to-assign");
    await userEvent.clear(within(dialog).getByLabelText("Amount"));
    await userEvent.type(within(dialog).getByLabelText("Amount"), "50");
    await userEvent.click(within(dialog).getByRole("button", { name: "Move €50" }));
    expect(budgetsApi.moveMoney).toHaveBeenCalledWith({ month: "2027-01", from: 3, to: null, amountCents: 5000, lowerYearly: false });
  });

  it("Cover Medical", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(month([{ ...MEDICAL, available_cents: -12000 }, { ...CAR, available_cents: 30000 }]));
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("button", { name: "Medical actions" }));
    await userEvent.click(screen.getByRole("menuitem", { name: /Cover from/ }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByLabelText("Amount")).toHaveValue("120");
    await userEvent.selectOptions(within(dialog).getByLabelText("From"), "4");
    await userEvent.click(within(dialog).getByRole("button", { name: "Cover €120" }));

    expect(budgetsApi.moveMoney).toHaveBeenCalledWith({ month: "2027-01", from: 4, to: 2, amountCents: 12000, lowerYearly: false });
  });

  it("Cover from To assign raises the fill", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(month([{ ...MEDICAL, filled_cents: 5000, available_cents: -12000 }]));
    renderPage();
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("button", { name: "Medical actions" }));
    await userEvent.click(screen.getByRole("menuitem", { name: /Cover from/ }));
    const dialog = screen.getByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("From"), "to-assign");
    await userEvent.click(within(dialog).getByRole("button", { name: "Cover €120" }));
    expect(budgetsApi.setFill).toHaveBeenCalledWith(2, "2027-01", 17000);
  });
});

// jsdom has no matchMedia, so the page renders at phone width.
describe("Budgets on a phone", () => {
  it("A phone-width screen", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    // The name opens the transactions; the rest of the row, the sheet.
    const name = screen.getByRole("link", { name: /^Groceries/ });
    expect(name.getAttribute("href")).toMatch(/^\/transactions\/all\?category=1&/);
    await userEvent.click(within(name.closest("li")).getByTestId("available"));
    expect(await screen.findByRole("dialog")).toHaveTextContent("Top up to €800");
  });

  it("Filling on a phone", async () => {
    renderPage();
    await screen.findByTestId("to-assign");
    expect(cell("Medical")).toHaveAttribute("inputmode", "decimal");
  });
});

// See specs/budget-overview, "A row's name opens its transactions" and
// "Every row has a menu".
describe("A row's name opens its transactions", () => {
  const DEC = "from=2026-12-01&to=2026-12-31";
  const href = (name) => screen.getByRole("link", { name }).getAttribute("href");

  it("A pot", async () => {
    renderPage("/budgets?month=2026-12");
    await screen.findByTestId("to-assign");
    expect(href(/^Groceries/)).toBe(`/transactions/all?category=1&subcategories=1&${DEC}`);
  });

  it("each row type lists what its Spent counts", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([
        { ...GROCERIES, category_name: "Food", spenders: [{ category_id: 7, category_name: "Takeout", spent_cents: 5000 }] },
        pot(9, "Home", "manual", { groups: true, spent_cents: 2500 }),
        pot(5, "Energy", "top_up", { parent_id: 9 }),
      ]),
    );
    renderPage("/budgets?month=2026-12");
    await screen.findByTestId("to-assign");

    expect(href(/^Food/)).toBe(`/transactions/all?category=1&subcategories=1&${DEC}`);
    expect(href(/^Takeout/)).toBe(`/transactions/all?category=7&${DEC}`);
    expect(href(/^Home$/)).toBe(`/transactions/all?category=9&subcategories=1&${DEC}`);
    expect(href(/^Home \(direct\)/)).toBe(`/transactions/all?category=9&${DEC}`);
    expect(href(/^Energy/)).toBe(`/transactions/all?category=5&${DEC}`);
  });

  it("Back to Budgets", async () => {
    renderPage("/budgets?month=2026-12");
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("link", { name: /^Groceries/ }));
    expect(screen.getByTestId("ledger")).toHaveTextContent("category=1");

    await userEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(await screen.findByTestId("where")).toHaveTextContent("month=2026-12");
  });

  it("Opening a sheet from the menu", async () => {
    renderPage("/budgets?month=2026-12");
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("button", { name: "Groceries actions" }));
    const transactions = screen.getByRole("menuitem", { name: "Transactions in December" });
    expect(transactions).toHaveAttribute("href", href(/^Groceries/));

    await userEvent.click(screen.getByRole("menuitem", { name: "Open Groceries" }));
    expect(await screen.findByRole("dialog")).toHaveTextContent("Top up to €800");
  });

  it("A row that had no menu", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([{ ...GROCERIES, category_name: "Food", spenders: [{ category_id: 7, category_name: "Takeout", spent_cents: 5000 }] }]),
    );
    renderPage("/budgets?month=2026-12");
    await screen.findByTestId("to-assign");
    await userEvent.click(screen.getByRole("button", { name: "Takeout actions" }));

    const items = within(screen.getByRole("menu")).getAllByRole("menuitem");
    expect(items.map((i) => i.textContent)).toEqual(["Open Takeout", "Transactions in December"]);
    expect(items[1]).toHaveAttribute("href", `/transactions/all?category=7&${DEC}`);
  });
});
