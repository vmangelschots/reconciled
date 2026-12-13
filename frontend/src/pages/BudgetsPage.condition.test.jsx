import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { BudgetsPage } from "./BudgetsPage";
import { ToastProvider } from "../components/ui/Toast";
import * as budgetsApi from "../api/budgets";
import * as categoriesApi from "../api/categories";
import * as reportsApi from "../api/reports";
import { envelopes, pot } from "../test/envelopes";

// Fill less while a reserve is below its goal: the editor in the budget sheet,
// the row's caption and the warning before unmarking a reserve - see
// specs/budget-overview.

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
  return {
    ...actual,
    listCategories: vi.fn(),
    updateCategory: vi.fn(),
    setCategoryCondition: vi.fn(),
    getReserveDependents: vi.fn(),
  };
});
vi.mock("../accounts/AccountsContext", async () => {
  const actual = await vi.importActual("../accounts/AccountsContext");
  return { ...actual, useAccounts: () => ({ accounts: [], loaded: true }) };
});

const BUFFER = {
  id: 1,
  name: "Buffer",
  parent: null,
  budget_kind: "save_up",
  is_reserve: true,
  reserve_goal_cents: 1000000,
  reserve_accounts: [],
  loans: [],
};
const SPENDING = { id: 2, name: "Spending money", parent: null, budget_kind: "top_up", condition: null, loans: [] };
const STREAMING = { id: 3, name: "Streaming", parent: null, budget_kind: "bills", loans: [] };

const HALVED = { reserve_id: 1, reserve_name: "Buffer", percent: 50 };

function spending(rule = {}) {
  return pot(2, "Spending money", "top_up", { rule: { amount_cents: 40000, ...rule } });
}

function show(pots) {
  budgetsApi.getEnvelopes.mockImplementation(async (m) => ({ ...envelopes(pots), month: m }));
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/budgets"]}>
      <ToastProvider>
        <BudgetsPage />
      </ToastProvider>
    </MemoryRouter>,
  );
}

async function open(name) {
  renderPage();
  await userEvent.click(await screen.findByRole("button", { name: `${name} actions` }));
  await userEvent.click(screen.getByRole("menuitem", { name: `Open ${name}` }));
  return screen.getByRole("dialog");
}

const row = (id) => document.querySelector(`[data-pot="${id}"]`);
const TOGGLE = /^Fill less while a reserve is below its goal/;

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2027, 0, 14));
  categoriesApi.listCategories.mockResolvedValue([BUFFER, SPENDING, STREAMING]);
  categoriesApi.updateCategory.mockResolvedValue({});
  categoriesApi.setCategoryCondition.mockResolvedValue({});
  categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [] });
  reportsApi.getSpendingCell.mockResolvedValue({ rows: [] });
  show([pot(1, "Buffer", "save_up", { rule: { amount_cents: 50000, cap_cents: 1000000 } }), spending(), pot(3, "Streaming", "bills", { bills: [] })]);
});
afterEach(() => vi.useRealTimers());

describe("Editing a condition in the budget sheet", () => {
  it("Adding the condition", async () => {
    const sheet = await open("Spending money");
    await userEvent.click(within(sheet).getByLabelText(TOGGLE));
    const form = within(sheet).getByRole("form", { name: "Condition" });
    expect(within(form).getByLabelText("Percentage")).toHaveValue("50");
    expect(within(form).getByLabelText("Reserve")).toHaveDisplayValue("Buffer");
    await userEvent.click(within(form).getByRole("button", { name: "Save condition" }));
    expect(categoriesApi.setCategoryCondition).toHaveBeenCalledWith(2, "top_up", { reserve_id: 1, percent: 50 });
    expect(await screen.findByText("Spending money fills 50% while Buffer is below its goal.")).toBeInTheDocument();
  });

  it("No reserve yet", async () => {
    categoriesApi.listCategories.mockResolvedValue([{ ...BUFFER, is_reserve: false }, SPENDING, STREAMING]);
    const sheet = await open("Spending money");
    expect(within(sheet).getByText("Mark a pot as a reserve to fill less while it's below its goal.")).toBeInTheDocument();
    expect(within(sheet).getByLabelText(TOGGLE)).toBeDisabled();
  });

  it("A percentage from 0 to 99", async () => {
    const sheet = await open("Spending money");
    await userEvent.click(within(sheet).getByLabelText(TOGGLE));
    const input = within(sheet).getByLabelText("Percentage");
    const save = within(sheet).getByRole("button", { name: "Save condition" });
    await userEvent.clear(input);
    await userEvent.type(input, "100");
    expect(save).toBeDisabled();
    await userEvent.clear(input);
    await userEvent.type(input, "0");
    expect(save).toBeEnabled();
  });

  it("Removing it", async () => {
    categoriesApi.listCategories.mockResolvedValue([BUFFER, { ...SPENDING, condition: HALVED }, STREAMING]);
    const sheet = await open("Spending money");
    expect(within(sheet).getByText(/50% while Buffer is below its goal/)).toBeInTheDocument();
    await userEvent.click(within(sheet).getByLabelText(TOGGLE));
    expect(categoriesApi.setCategoryCondition).toHaveBeenCalledWith(2, "top_up", null);
  });

  it("Not offered on bills", async () => {
    const sheet = await open("Streaming");
    expect(within(sheet).queryByLabelText(TOGGLE)).toBeNull();
  });

  it("A reserve can't pick itself", async () => {
    const sheet = await open("Buffer");
    // Buffer is the only reserve, so it has none to look at.
    expect(within(sheet).queryByLabelText(TOGGLE)).toBeNull();
  });
});

describe("A reduced pot's caption", () => {
  it("Halved", async () => {
    show([spending({ condition: { ...HALVED, holds: true, amount_cents: 20000 } })]);
    renderPage();
    await screen.findByRole("button", { name: "Spending money actions" });
    expect(row(2)).toHaveTextContent("Top up to €200 (50%) · Buffer below goal");
    expect(within(row(2)).getByText(/Buffer below goal/)).toHaveClass("text-ink-secondary");
  });

  it("Not halved", async () => {
    show([spending({ condition: { ...HALVED, holds: false } })]);
    renderPage();
    await screen.findByRole("button", { name: "Spending money actions" });
    expect(row(2)).toHaveTextContent("Top up to €400 · 50% while Buffer is below goal");
  });
});

describe("The rule editor while halved", () => {
  it("Shows and keeps the rule's full amount", async () => {
    show([spending({ condition: { ...HALVED, holds: true, amount_cents: 20000 } })]);
    categoriesApi.listCategories.mockResolvedValue([BUFFER, { ...SPENDING, condition: HALVED }, STREAMING]);
    const sheet = await open("Spending money");
    expect(within(sheet).getByDisplayValue("400")).toBeInTheDocument();
    expect(within(sheet).queryByDisplayValue("200")).toBeNull();
  });
});

describe("Unmarking a reserve that others depend on", () => {
  it("Two pots depend on Buffer", async () => {
    categoriesApi.getReserveDependents.mockResolvedValue({
      dependents: [
        { category_id: 4, category_name: "Hobbies" },
        { category_id: 2, category_name: "Spending money" },
      ],
    });
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    const dialog = await screen.findByRole("dialog", { name: "Unmark Buffer?" });
    expect(within(dialog).getByText("Hobbies and Spending money will fill their full amount again.")).toBeInTheDocument();
    expect(categoriesApi.updateCategory).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Unmark" }));
    expect(categoriesApi.updateCategory).toHaveBeenCalledWith(1, { is_reserve: false });
  });

  it("One pot depends on Buffer", async () => {
    categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [{ category_id: 2, category_name: "Spending money" }] });
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    const dialog = await screen.findByRole("dialog", { name: "Unmark Buffer?" });
    expect(within(dialog).getByText("Spending money will fill its full amount again.")).toBeInTheDocument();
  });

  it("Cancel keeps the reserve", async () => {
    categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [{ category_id: 2, category_name: "Spending money" }] });
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    const dialog = await screen.findByRole("dialog", { name: "Unmark Buffer?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(categoriesApi.updateCategory).not.toHaveBeenCalled();
  });

  it("Without dependents it unmarks straight away", async () => {
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    expect(categoriesApi.updateCategory).toHaveBeenCalledWith(1, { is_reserve: false });
  });
});
