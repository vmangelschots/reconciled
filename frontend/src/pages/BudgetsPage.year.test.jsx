import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { BudgetsPage } from "./BudgetsPage";
import { ToastProvider } from "../components/ui/Toast";
import * as budgetsApi from "../api/budgets";
import * as categoriesApi from "../api/categories";
import * as plansApi from "../api/plans";
import { formatMoneyWhole as whole } from "../lib/money";

vi.mock("../api/reports", () => ({ getSpendingCell: vi.fn() }));
vi.mock("../api/transactions", () => ({ updateTransaction: vi.fn(), getReviewCount: vi.fn() }));
vi.mock("../api/budgets", () => ({ getEnvelopes: vi.fn(), getBudgetSettings: vi.fn(), setBudgetStartMonth: vi.fn() }));
vi.mock("../api/categories", async () => {
  const actual = await vi.importActual("../api/categories");
  return { ...actual, listCategories: vi.fn() };
});
vi.mock("../api/plans", () => ({
  listPlans: vi.fn(),
  getCurrentPlan: vi.fn(),
  getPlan: vi.fn(),
  createPlan: vi.fn(),
  updatePlan: vi.fn(),
  deletePlan: vi.fn(),
  duplicatePlan: vi.fn(),
  setPlanBudget: vi.fn(),
  removePlanBudget: vi.fn(),
  setPlanBills: vi.fn(),
  takeCurrentIntoPlan: vi.fn(),
  addPlanCategory: vi.fn(),
  addIncomeLine: vi.fn(),
  updateIncomeLine: vi.fn(),
  deleteIncomeLine: vi.fn(),
  getIncomeSuggestions: vi.fn(),
  previewApply: vi.fn(),
  applyPlan: vi.fn(),
}));

const CATEGORIES = [
  { id: 1, name: "Groceries", parent: null, budget_kind: "top_up", monthly_limits: { default_cents: 65000, defaults: [], override_count: 0 } },
  { id: 2, name: "Holidays", parent: null, budget_kind: "top_up", monthly_limits: { default_cents: 25000, defaults: [], override_count: 0 } },
  { id: 3, name: "Income", parent: null, budget_kind: "top_up", monthly_limits: { default_cents: null, defaults: [], override_count: 0 } },
];

const months = (cents) => Array(12).fill(cents);

function row(extra) {
  return {
    category_id: 1, category_name: "Groceries", parent_id: null, kind: "top_up", locked: false,
    months: months(65000), default_cents: 65000, exceptions: {}, amount_cents: null, due: null, bills: [],
    year_cents: 780000, covered_by_parent: false, counted: true, plan_cents: 780000, actual_cents: 760000,
    heading_cents: null, current: null, change_cents: null, changed: false, changed_since_copy: null, loans: [],
    ...extra,
  };
}

const CURRENT_PLAN = { id: null, year: 2027, kind: "current", name: "Current budget" };
const LEAN = { id: 7, year: 2027, kind: "draft", name: "Lean", from_month: 1, applied_at: null };

function view(extra = {}) {
  return {
    plan: CURRENT_PLAN,
    year: 2027,
    from_month: 1,
    actual: { kind: "last_12", from: "2025-11-01", until: "2026-10-31" },
    split_month: null,
    income: [{ id: 4, name: "Salary", amount_cents: 320000, per: "month", extra: {}, category_id: 3, plan_cents: 3840000, actual_cents: 3800000, heading_cents: null }],
    rows: [row(), row({ category_id: 2, category_name: "Holidays", months: months(25000), default_cents: 25000, plan_cents: 300000, actual_cents: 250000 })],
    not_in_plan_cents: 310000,
    totals: {
      income_cents: 3840000, expenses_cents: 1080000, left_cents: 2760000, share: 72,
      actual_income_cents: 3800000, actual_expenses_cents: 1320000, change_left_cents: null, heading_left_cents: null,
    },
    has_income: true,
    has_budgets: true,
    ...extra,
  };
}

function draftView(extra = {}) {
  return view({
    plan: LEAN,
    rows: [
      row({
        default_cents: 60000, months: months(60000), plan_cents: 720000, changed: true, change_cents: -60000,
        current: { kind: "top_up", plan_cents: 780000, display_cents: 65000 },
      }),
      row({
        category_id: 2, category_name: "Holidays", months: months(25000), default_cents: 25000, plan_cents: 300000,
        current: { kind: "top_up", plan_cents: 300000, display_cents: 25000 },
      }),
    ],
    totals: { ...view().totals, left_cents: 2820000, change_left_cents: 60000 },
    ...extra,
  });
}

const LIST = { year: 2027, first_year: 2025, last_year: 2027, can_draft: true, drafts: [], history: [] };

function Where() {
  const location = useLocation();
  return <p data-testid="where">{location.search}</p>;
}

function renderPage(path) {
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
        </Routes>
      </ToastProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 9, 24));
  categoriesApi.listCategories.mockResolvedValue(CATEGORIES);
  budgetsApi.getEnvelopes.mockImplementation(async (month) => ({
    month, start_month: "2026-01", started: true, current: true, pots: [], income: [],
    headline: {
      to_assign_cents: 0, shortfall_cents: 0, waiting_cents: 0, filled_cents: 0, spent_cents: 0, fill_all_cents: 0,
      verdict: { kind: "open", to_fill: 0, below_zero: 0 },
    },
    attention: { shortfall: null, below_zero: [], by_date: [], bills: [] },
  }));
  plansApi.listPlans.mockResolvedValue(LIST);
  plansApi.getCurrentPlan.mockResolvedValue(view());
  plansApi.getPlan.mockResolvedValue(draftView());
  plansApi.getIncomeSuggestions.mockResolvedValue({ suggestions: [] });
});
afterEach(() => vi.useRealTimers());

describe("Month and Year views", () => {
  it("goes from October to the year and back", async () => {
    renderPage("/budgets?month=2026-10");
    await userEvent.click(await screen.findByRole("button", { name: "Year" }));

    expect(screen.getByTestId("where")).toHaveTextContent("?view=year&year=2026");
    await waitFor(() => expect(plansApi.getCurrentPlan).toHaveBeenCalledWith(2026));
    await userEvent.click(screen.getByRole("button", { name: "Month" }));
    expect(screen.getByTestId("where")).toHaveTextContent("?month=2026-10");
  });

  it("opens a link to the Year view of 2027", async () => {
    renderPage("/budgets?view=year&year=2027");

    expect(await screen.findByText("2027")).toBeInTheDocument();
    expect(plansApi.getCurrentPlan).toHaveBeenCalledWith(2027);
  });

  it("plans next year but no further", async () => {
    renderPage("/budgets?view=year&year=2026");
    await waitFor(() => expect(plansApi.listPlans).toHaveBeenCalledWith(2026));

    await userEvent.click(screen.getByRole("button", { name: "Next year" }));
    expect(screen.getByTestId("where")).toHaveTextContent("year=2027");
    await waitFor(() => expect(screen.getByRole("button", { name: "Next year" })).toBeDisabled());
  });

  it("holds the year and plan in the address", async () => {
    plansApi.listPlans.mockResolvedValue({ ...LIST, drafts: [LEAN] });
    renderPage("/budgets?view=year&year=2027");

    await userEvent.click(await screen.findByRole("button", { name: "Lean" }));

    expect(screen.getByTestId("where")).toHaveTextContent("?view=year&year=2027&plan=7");
    await waitFor(() => expect(plansApi.getPlan).toHaveBeenCalledWith(7));
  });
});

describe("Current budget", () => {
  it("Filled and spent", async () => {
    plansApi.getCurrentPlan.mockResolvedValue(
      view({
        actual: { kind: "so_far", from: "2027-01-01", until: "2027-06-14" },
        rows: [row({ category_id: 3, category_name: "Clothing", kind: "yearly", amount_cents: 120000, plan_cents: 120000, actual_cents: 65000, filled_cents: 50000 })],
        totals: { ...view().totals, actual_filled_cents: 50000, actual_expenses_cents: 65000 },
      }),
    );
    renderPage("/budgets?view=year&year=2027");
    const clothing = await screen.findByRole("button", { name: "Open Clothing" });
    expect(clothing).toHaveTextContent(whole(120000));
    expect(clothing).toHaveTextContent(`${whole(50000)} filled`);
    expect(clothing).toHaveTextContent(whole(65000));
    expect(screen.getByText(new RegExp(`${whole(50000)} filled · ${whole(65000)} spent so far`))).toBeInTheDocument();
  });

  it("shows the real budget with left to assign", async () => {
    renderPage("/budgets?view=year&year=2027");

    expect(await screen.findByText(whole(2760000))).toBeInTheDocument();
    expect(screen.getByText(/72% of/)).toBeInTheDocument();
    expect(screen.getByText("Plan only")).toBeInTheDocument();
    expect(screen.getAllByText("Last 12 mo (Nov–Oct)").length).toBe(2);
    expect(screen.queryByRole("region", { name: "Draft" })).toBeNull();
  });

  it("opens a row read-only, offering a new draft", async () => {
    plansApi.createPlan.mockResolvedValue({ ...LEAN, name: "2027 plan" });
    renderPage("/budgets?view=year&year=2027");
    await userEvent.click(await screen.findByRole("button", { name: "Open Groceries" }));

    const sheet = screen.getByRole("dialog");
    expect(within(sheet).queryByRole("button", { name: /Save/ })).toBeNull();
    expect(within(sheet).getByRole("link", { name: "Open in month view" })).toBeInTheDocument();
    await userEvent.click(within(sheet).getByRole("button", { name: "Change in a new draft" }));

    expect(plansApi.createPlan).toHaveBeenCalledWith({ year: 2027 });
    await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent("plan=7&category=1"));
  });

  it("changes in the latest draft when one exists", async () => {
    plansApi.listPlans.mockResolvedValue({ ...LIST, drafts: [LEAN] });
    renderPage("/budgets?view=year&year=2027");
    await userEvent.click(await screen.findByRole("button", { name: "Open Groceries" }));

    const sheet = screen.getByRole("dialog");
    expect(within(sheet).getByRole("button", { name: "Change in a new draft" })).toBeInTheDocument();
    await userEvent.click(within(sheet).getByRole("button", { name: "Change in Lean" }));

    expect(plansApi.createPlan).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent("?view=year&year=2027&plan=7&category=1"));
  });

  it("says when a plan is short of income", async () => {
    plansApi.getCurrentPlan.mockResolvedValue(
      view({ totals: { ...view().totals, income_cents: 4260000, expenses_cents: 4400000, left_cents: -140000, share: -3 } }),
    );
    renderPage("/budgets?view=year&year=2027");

    expect(await screen.findByText(whole(140000))).toHaveClass("text-critical");
    expect(screen.getByText("short")).toBeInTheDocument();
  });

  it("asks for income on a first visit", async () => {
    plansApi.getCurrentPlan.mockResolvedValue(view({ income: [], has_income: false }));
    renderPage("/budgets?view=year&year=2027");

    expect(await screen.findByText("Add income to see what's left to assign.", { exact: false })).toBeInTheDocument();
    expect(screen.getByText("planned fills")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Add income line" })).toBeInTheDocument();
  });

  it("suggests income from the forecast", async () => {
    plansApi.getCurrentPlan.mockResolvedValue(view({ income: [], has_income: false }));
    plansApi.getIncomeSuggestions.mockResolvedValue({
      suggestions: [{ name: "Salary", amount_cents: 320000, per: "month", category: 3, source: "forecast" }],
    });
    plansApi.addIncomeLine.mockResolvedValue({ id: 9 });
    renderPage("/budgets?view=year&year=2027");

    await userEvent.click(await screen.findByRole("button", { name: "Add" }));

    expect(plansApi.addIncomeLine).toHaveBeenCalledWith({ year: 2027 }, { name: "Salary", amount_cents: 320000, per: "month", category: 3 });
  });

  it("names the plan income goes to", async () => {
    renderPage("/budgets?view=year&year=2027");
    await userEvent.click(await screen.findByRole("button", { name: "Add" }));

    expect(screen.getByRole("heading", { name: "Add income to Current 2027" })).toBeInTheDocument();
    expect(screen.getByLabelText("Name")).toBeInTheDocument();
  });

  it("says when there is nothing to plan yet", async () => {
    plansApi.getCurrentPlan.mockResolvedValue(view({ income: [], rows: [], has_income: false, has_budgets: false }));
    renderPage("/budgets?view=year&year=2027");

    expect(await screen.findByText(/Nothing to plan yet/)).toBeInTheDocument();
  });

  it("offers no new draft for a past year", async () => {
    plansApi.listPlans.mockResolvedValue({ ...LIST, year: 2025, can_draft: false });
    renderPage("/budgets?view=year&year=2025");

    await screen.findByText(whole(2760000));
    expect(screen.queryByRole("button", { name: "New draft" })).toBeNull();
  });
});

describe("The current year", () => {
  const SPLIT = {
    year: 2026, split_month: 6, actual: { kind: "so_far", from: "2026-01-01", until: "2026-06-14" },
    rows: [row({ actual_cents: 320000, heading_cents: 680000 })],
  };

  it("heads for spending without income", async () => {
    plansApi.getCurrentPlan.mockResolvedValue(
      view({ ...SPLIT, income: [], has_income: false, totals: { ...view().totals, heading_expenses_cents: 900000, heading_left_cents: null } }),
    );
    renderPage("/budgets?view=year&year=2026");

    expect(await screen.findByText(`${whole(900000)} spent`)).toBeInTheDocument();
  });

  it("splits a row into so far and still to come", async () => {
    plansApi.getCurrentPlan.mockResolvedValue(view(SPLIT));
    renderPage("/budgets?view=year&year=2026");

    const groceries = await screen.findByRole("button", { name: "Open Groceries" });
    expect(groceries).toHaveTextContent(`${whole(320000)} so far · ${whole(360000)} still to come`);
  });
});

describe("Drafts", () => {
  beforeEach(() => plansApi.listPlans.mockResolvedValue({ ...LIST, drafts: [{ ...LEAN, name: "New car", id: 8 }, LEAN] }));

  it("lists the drafts as chips after Current", async () => {
    renderPage("/budgets?view=year&year=2027");

    const chips = await screen.findByLabelText("Plans");
    await waitFor(() =>
      expect(within(chips).getAllByRole("button", { pressed: false }).map((b) => b.textContent)).toEqual(["New car", "Lean"]),
    );
  });

  it("marks a draft and shows its changes against Current", async () => {
    renderPage("/budgets?view=year&year=2027&plan=7");

    const bar = await screen.findByRole("region", { name: "Draft" });
    expect(within(bar).getByText(/not your budget yet/)).toBeInTheDocument();
    expect(screen.getByText(`${whole(60000, { signed: true })} vs Current`)).toBeInTheDocument();
    const groceries = screen.getByRole("button", { name: "Open Groceries" });
    expect(within(groceries).getByText(whole(780000))).toHaveClass("line-through");
    expect(within(groceries).getAllByText(whole(-60000, { signed: true })).length).toBeGreaterThan(0);
    const holidays = screen.getByRole("button", { name: "Open Holidays" });
    expect(within(holidays).queryByText(/\+|−|-€/)).toBeNull();
  });

  it("shows a kind switch with the same total", async () => {
    plansApi.getPlan.mockResolvedValue(
      draftView({
        rows: [
          row({
            category_id: 2, category_name: "Holidays", months: months(25000), default_cents: 25000, plan_cents: 300000,
            changed: true, change_cents: 0, current: { kind: "yearly", plan_cents: 300000, display_cents: 300000 },
          }),
        ],
      }),
    );
    renderPage("/budgets?view=year&year=2027&plan=7");

    const holidays = await screen.findByRole("button", { name: "Open Holidays" });
    expect(within(holidays).queryByText(whole(300000), { selector: ".line-through" })).toBeNull();
    expect(within(holidays).getByText("Yearly → Top up to")).toHaveClass("text-warning");
  });

  it("flags a row whose budget changed since the copy", async () => {
    plansApi.getPlan.mockResolvedValue(
      draftView({ rows: [row({ changed_since_copy: { from_cents: 12000, to_cents: 14000 } })] }),
    );
    plansApi.takeCurrentIntoPlan.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");

    expect(await screen.findByText(/Budget changed €120 → €140 since the copy/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Open Groceries" }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Use €140" }));
    expect(plansApi.takeCurrentIntoPlan).toHaveBeenCalledWith(7, 1);
  });

  it("edits a row in the draft", async () => {
    plansApi.setPlanBudget.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Groceries" }));

    const sheet = screen.getByRole("dialog");
    expect(within(sheet).getByText("Editing draft Lean")).toBeInTheDocument();
    const amount = within(sheet).getByLabelText("Amount");
    await userEvent.clear(amount);
    await userEvent.type(amount, "600");
    await userEvent.click(within(sheet).getByRole("button", { name: "Different amount in some months" }));
    await userEvent.type(within(sheet).getByLabelText("December"), "800");
    await userEvent.click(within(sheet).getByRole("button", { name: "Save to draft" }));

    expect(plansApi.setPlanBudget).toHaveBeenCalledWith(7, 1, { kind: "top_up", default_cents: 60000, months: { 12: 80000 } });
  });

  it("Save up to in a draft", async () => {
    plansApi.setPlanBudget.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Holidays" }));

    const sheet = screen.getByRole("dialog");
    await userEvent.selectOptions(within(sheet).getByLabelText("Rule"), "save_up");
    expect(within(sheet).queryByRole("note")).toBeNull();
    const amount = within(sheet).getByLabelText("Amount");
    await userEvent.clear(amount);
    await userEvent.type(amount, "300");
    await userEvent.type(within(sheet).getByLabelText("Maximum"), "100");
    expect(within(sheet).getByText(`The maximum can't be below ${whole(30000)}.`)).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Save to draft" })).toBeDisabled();

    await userEvent.clear(within(sheet).getByLabelText("Maximum"));
    await userEvent.type(within(sheet).getByLabelText("Maximum"), "1600");
    await userEvent.click(within(sheet).getByRole("button", { name: "Save to draft" }));
    expect(plansApi.setPlanBudget).toHaveBeenCalledWith(7, 2, { kind: "save_up", default_cents: 30000, cap_cents: 160000, months: {} });
  });

  it("replaces the save toast rather than stacking", async () => {
    plansApi.setPlanBudget.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    for (const name of ["Groceries", "Holidays"]) {
      await userEvent.click(await screen.findByRole("button", { name: `Open ${name}` }));
      await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Save to draft" }));
      await screen.findByText(`${name} saved to Lean.`);
    }

    expect(screen.queryByText("Groceries saved to Lean.")).toBeNull();
  });

  it("resets a month back to the default", async () => {
    plansApi.getPlan.mockResolvedValue(draftView({ rows: [row({ exceptions: { 12: 80000 } })] }));
    plansApi.setPlanBudget.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Groceries" }));

    const sheet = screen.getByRole("dialog");
    await userEvent.click(within(sheet).getByRole("button", { name: "Reset December" }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Save to draft" }));

    expect(plansApi.setPlanBudget).toHaveBeenCalledWith(7, 1, { kind: "top_up", default_cents: 65000, months: {} });
  });

  it("warns when the kind switches", async () => {
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Holidays" }));

    const sheet = screen.getByRole("dialog");
    await userEvent.selectOptions(within(sheet).getByLabelText("Rule"), "yearly");

    expect(within(sheet).getByRole("note")).toHaveTextContent(
      "Applying this switches Holidays to Yearly for every month, earlier ones included, and its Top up to amounts go.",
    );
  });

  it("keeps earlier months read-only when correcting mid-year", async () => {
    plansApi.getPlan.mockResolvedValue(draftView({ plan: { ...LEAN, from_month: 7 } }));
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Groceries" }));

    const sheet = screen.getByRole("dialog");
    await userEvent.click(within(sheet).getByRole("button", { name: "Different amount in some months" }));
    expect(within(sheet).queryByLabelText("June")).toBeNull();
    expect(within(sheet).getByLabelText("July")).toBeInTheDocument();
    expect(within(sheet).getByText(`Jan–Jun: real budget, ${whole(60000)}`)).toBeInTheDocument();
  });

  it("marks a kept month that won't apply after moving the from month", async () => {
    plansApi.getPlan.mockResolvedValue(draftView({ plan: { ...LEAN, from_month: 9 }, rows: [row({ kept: { 8: 90000 } })] }));
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Groceries" }));

    const sheet = screen.getByRole("dialog");
    await userEvent.click(within(sheet).getByRole("button", { name: "Different amount in some months" }));
    expect(within(sheet).getByText(`Aug ${whole(90000)} won't apply: before September.`)).toBeInTheDocument();
    expect(within(sheet).queryByLabelText("August")).toBeNull();
  });

  it("removes the budget in the draft", async () => {
    plansApi.removePlanBudget.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Groceries" }));
    await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Remove rule" }));

    expect(plansApi.removePlanBudget).toHaveBeenCalledWith(7, 1);
  });

  it("sets a bill to end in December", async () => {
    plansApi.getPlan.mockResolvedValue(
      draftView({ rows: [row({ category_id: 2, category_name: "Gym", kind: "bills", bills: [{ name: "Gym", day: 1, amount_cents: 3000, from_month: 1, until_month: null }] })] }),
    );
    plansApi.setPlanBills.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Open Gym" }));

    const sheet = screen.getByRole("dialog");
    await userEvent.click(within(sheet).getByRole("combobox", { name: "Last month" }));
    await userEvent.click(screen.getByRole("option", { name: "until Dec" }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Save to draft" }));

    expect(plansApi.setPlanBills).toHaveBeenCalledWith(7, 2, [{ name: "Gym", day: 1, amount_cents: 3000, from_month: 1, until_month: 12 }]);
  });

  it("adds a real category from the draft", async () => {
    plansApi.addPlanCategory.mockResolvedValue({ id: 11, name: "Car fund" });
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Add category" }));

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("added to your categories now and stays if you delete this draft");
    await userEvent.type(within(dialog).getByLabelText("Category name"), "Car fund");
    await userEvent.click(within(dialog).getByRole("button", { name: "Add" }));

    expect(plansApi.addPlanCategory).toHaveBeenCalledWith(7, "Car fund");
  });

  it("deletes a draft from its menu", async () => {
    plansApi.deletePlan.mockResolvedValue(null);
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Lean actions" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete draft" }));

    expect(plansApi.deletePlan).toHaveBeenCalledWith(7);
    await waitFor(() => expect(screen.getByTestId("where")).not.toHaveTextContent("plan="));
    expect(screen.getByTestId("where")).toHaveTextContent("?view=year&year=2027");
  });
});

describe("Applying", () => {
  const PREVIEW = {
    from_month: 1,
    changes: [
      {
        category_id: 2, category_name: "Holidays", from_kind: "top_up", to_kind: "yearly",
        kind_switch: { removes: { defaults: 1, overrides: 0, yearly_years: 0, bills: 0 } },
        remove: false, give: false, from_cents: null, to_cents: 300000, per: "year", exceptions: null, bills: null,
      },
      {
        category_id: 1, category_name: "Groceries", from_kind: "top_up", to_kind: "top_up", kind_switch: null,
        remove: false, give: false, from_cents: 65000, to_cents: 60000, per: "month", exceptions: null, bills: null,
      },
    ],
    income: null,
    part_spent_cents: null,
    nothing_to_apply: false,
    changed_since_copy: [{ category_id: 5, category_name: "Transport", from_cents: 12000, to_cents: 14000, draft_cents: 12000 }],
  };

  it("previews Lean, kind switches first", async () => {
    plansApi.previewApply.mockResolvedValue(PREVIEW);
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Apply…" }));

    const dialog = screen.getByRole("dialog");
    const items = await within(dialog).findAllByRole("listitem");
    expect(items[0]).toHaveTextContent(`Holidays becomes Yearly ${whole(300000)}`);
    expect(items[0]).toHaveTextContent("its monthly amounts go");
    expect(items[1]).toHaveTextContent(`${whole(65000)} → ${whole(60000)} a month`);
    expect(dialog).toHaveTextContent(`Transport: the draft keeps ${whole(12000)}, the budget has ${whole(14000)} now.`);
    expect(plansApi.previewApply).toHaveBeenCalledWith(7, 1);
  });

  it("saves the month picked in the dialog to the draft", async () => {
    vi.setSystemTime(new Date(2027, 1, 10));
    plansApi.listPlans.mockResolvedValue({ ...LIST, last_year: 2028 });
    plansApi.getPlan.mockResolvedValue(draftView({ plan: { ...LEAN, from_month: 3, name: "Rest of 2027" } }));
    plansApi.previewApply.mockResolvedValue(PREVIEW);
    plansApi.updatePlan.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Apply…" }));

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("except where a kind switch below changes them");
    await userEvent.click(within(dialog).getByRole("combobox", { name: "Apply from" }));
    await userEvent.click(screen.getByRole("option", { name: "April 2027" }));

    expect(plansApi.updatePlan).toHaveBeenCalledWith(7, { from_month: 4 });
    await waitFor(() => expect(plansApi.previewApply).toHaveBeenLastCalledWith(7, 4));
  });

  it("changes nothing on Cancel", async () => {
    plansApi.previewApply.mockResolvedValue(PREVIEW);
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Apply…" }));
    await userEvent.click(await screen.findByRole("button", { name: "Cancel" }));

    expect(plansApi.applyPlan).not.toHaveBeenCalled();
  });

  it("says when there is nothing to apply", async () => {
    plansApi.previewApply.mockResolvedValue({ ...PREVIEW, changes: [], changed_since_copy: [], nothing_to_apply: true });
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Apply…" }));

    expect(await screen.findByText(/Nothing to apply/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Apply from/ })).toBeNull();
  });

  it("warns about a month under way", async () => {
    vi.setSystemTime(new Date(2027, 5, 14));
    plansApi.listPlans.mockResolvedValue({ ...LIST, last_year: 2028 });
    plansApi.getPlan.mockResolvedValue(draftView({ plan: { ...LEAN, from_month: 6 } }));
    plansApi.previewApply.mockResolvedValue({ ...PREVIEW, from_month: 6, part_spent_cents: 42000 });
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Apply…" }));

    expect(await screen.findByText(`June is under way. ${whole(42000)} already spent counts against the new amounts.`, { exact: false }))
      .toBeInTheDocument();
  });

  it("lands on Current after applying", async () => {
    plansApi.previewApply.mockResolvedValue(PREVIEW);
    plansApi.applyPlan.mockResolvedValue({});
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Apply…" }));
    await userEvent.click(await screen.findByRole("button", { name: "Apply from January" }));

    expect(plansApi.applyPlan).toHaveBeenCalledWith(7, 1);
    expect(await screen.findByText("Lean applied from January 2027.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open January" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId("where")).not.toHaveTextContent("plan="));
  });

  it("keeps the dialog open when applying fails", async () => {
    plansApi.previewApply.mockResolvedValue(PREVIEW);
    plansApi.applyPlan.mockRejectedValue(Object.assign(new Error("x"), { data: { detail: "Something went wrong." } }));
    renderPage("/budgets?view=year&year=2027&plan=7");
    await userEvent.click(await screen.findByRole("button", { name: "Apply…" }));
    await userEvent.click(await screen.findByRole("button", { name: "Apply from January" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong.");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("keeps an applied draft as a record", async () => {
    const applied = { ...LEAN, kind: "applied", from_month: 7, applied_at: "2027-06-12T09:00:00Z", name: "Rest of 2027" };
    plansApi.listPlans.mockResolvedValue({ ...LIST, history: [applied] });
    plansApi.getPlan.mockResolvedValue(draftView({ plan: applied }));
    renderPage("/budgets?view=year&year=2027");
    await userEvent.click(await screen.findByRole("button", { name: /History/ }));
    await userEvent.click(screen.getByRole("button", { name: /Rest of 2027/ }));

    const record = await screen.findByRole("region", { name: "Applied plan" });
    expect(within(record).getByText("Rest of 2027")).toBeInTheDocument();
    expect(within(record).getByText(/^Applied (12 Jun|Jun 12), from July$/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /History/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Duplicate" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Draft" })).toBeNull();
  });
});

describe("Ways in from the month view", () => {
  it("plans the rest of the year", async () => {
    plansApi.createPlan.mockResolvedValue({ ...LEAN, id: 12, name: "Rest of 2026" });
    renderPage("/budgets");
    await userEvent.click(await screen.findByRole("button", { name: "Plan the rest of the year" }));

    expect(plansApi.createPlan).toHaveBeenCalledWith({ year: 2026 });
  });

  it("offers Plan 2027 from November", async () => {
    vi.setSystemTime(new Date(2026, 10, 16));
    plansApi.listPlans.mockResolvedValue({ ...LIST, drafts: [] });
    renderPage("/budgets");

    expect(await screen.findByRole("link", { name: "Plan 2027 →" })).toHaveAttribute("href", "/budgets?view=year&year=2027");
    expect(plansApi.listPlans).toHaveBeenCalledWith(2027);
  });

  it("continues planning once a draft exists", async () => {
    vi.setSystemTime(new Date(2026, 10, 16));
    plansApi.listPlans.mockResolvedValue({ ...LIST, drafts: [LEAN] });
    renderPage("/budgets");

    expect(await screen.findByRole("link", { name: "Continue planning 2027 · Lean →" })).toHaveAttribute(
      "href",
      "/budgets?view=year&year=2027&plan=7",
    );
  });

  it("offers neither once 2027 is planned", async () => {
    vi.setSystemTime(new Date(2026, 10, 16));
    plansApi.listPlans.mockResolvedValue({ ...LIST, history: [{ ...LEAN, kind: "applied" }] });
    renderPage("/budgets");

    await screen.findByRole("button", { name: "Plan the rest of the year" });
    await waitFor(() => expect(plansApi.listPlans).toHaveBeenCalled());
    expect(screen.queryByRole("link", { name: /Plan 2027|Continue planning/ })).toBeNull();
  });

  it("has no Plan the rest of the year in December", async () => {
    vi.setSystemTime(new Date(2026, 11, 3));
    renderPage("/budgets");

    await screen.findByRole("button", { name: "Year" });
    await waitFor(() => expect(budgetsApi.getEnvelopes).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: "Plan the rest of the year" })).toBeNull();
  });
});

// jsdom has no matchMedia, so these render at phone width.
describe("Year plans on a phone", () => {
  it("shows a draft's rows with their change, the bar above the tab bar", async () => {
    renderPage("/budgets?view=year&year=2027&plan=7");

    const bar = await screen.findByRole("region", { name: "Draft" });
    expect(bar).toHaveClass("fixed", "flex-col");
    expect(within(bar).getByText("Lean")).toBeInTheDocument();
    expect(within(bar).getByText(/draft, not your budget yet/)).toBeInTheDocument();
    expect(screen.getByText("Plan · Change")).toBeInTheDocument();
  });

  it("lifts notifications above the draft bar", async () => {
    const { unmount } = renderPage("/budgets?view=year&year=2027&plan=7");
    await screen.findByRole("region", { name: "Draft" });

    expect(document.documentElement.style.getPropertyValue("--toast-lift")).toBe("6.5rem");
    unmount();
    expect(document.documentElement.style.getPropertyValue("--toast-lift")).toBe("");
  });

  it("shows Actual on Current", async () => {
    renderPage("/budgets?view=year&year=2027");

    expect(await screen.findByText("Plan · Last 12 mo (Nov–Oct)")).toBeInTheDocument();
  });
});
