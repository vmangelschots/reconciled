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

// Reserves and saving marks in the budget sheet, and a reserve's row - see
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
    getReserveDependents: vi.fn().mockResolvedValue({ dependents: [] }),
  };
});
const ACCOUNTS = [
  { id: 7, name: "Crelan", tier: "everyday", current_balance_cents: 320000 },
  { id: 8, name: "Spaarrekening", tier: "savings", current_balance_cents: 1200000 },
  { id: 9, name: "Bond 2027", tier: "investments", current_balance_cents: 1000000 },
];
vi.mock("../accounts/AccountsContext", async () => {
  const actual = await vi.importActual("../accounts/AccountsContext");
  return { ...actual, useAccounts: () => ({ accounts: ACCOUNTS, loaded: true }) };
});

const CATEGORIES = [
  { id: 1, name: "Buffer", parent: null, budget_kind: "save_up", is_reserve: false, reserve_accounts: [], loans: [] },
  { id: 2, name: "Pension", parent: null, budget_kind: "add_monthly", counts_as_saving: false, loans: [] },
  { id: 3, name: "Mortgage", parent: null, budget_kind: "bills", loans: [{ account_id: 11, name: "Mortgage" }] },
];

function buffer(reserve = null, fields = {}) {
  return pot(1, "Buffer", "save_up", {
    rule: { amount_cents: 50000, cap_cents: 1000000 },
    available_cents: 1000000,
    reserve,
    ...fields,
  });
}

const PENSION = pot(2, "Pension", "add_monthly", { rule: { amount_cents: 15000 } });
const MORTGAGE = pot(3, "Mortgage", "bills", { loan: true, bills: [] });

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

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2027, 0, 14));
  categoriesApi.listCategories.mockResolvedValue(CATEGORIES);
  categoriesApi.updateCategory.mockResolvedValue({});
  reportsApi.getSpendingCell.mockResolvedValue({ rows: [] });
  show([buffer(), PENSION, MORTGAGE]);
});
afterEach(() => vi.useRealTimers());

describe("Marking a reserve in the budget sheet", () => {
  it("Making the buffer a reserve", async () => {
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    await userEvent.type(within(sheet).getByLabelText("Goal"), "20000");
    await userEvent.click(within(sheet).getByLabelText(/Bond 2027/));
    await userEvent.click(within(sheet).getByRole("button", { name: "Save reserve" }));
    expect(categoriesApi.updateCategory).toHaveBeenCalledWith(1, {
      is_reserve: true,
      reserve_goal_cents: 2000000,
      reserve_account_ids: [9],
    });
    expect(await screen.findByText("Buffer is a reserve now.")).toBeInTheDocument();
  });

  it("Says a reserve's money counts as free money", async () => {
    const sheet = await open("Buffer");
    expect(within(sheet).getByText(/counts as free money/)).toBeInTheDocument();
  });

  it("Only off-budget accounts to pick", async () => {
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    const form = within(sheet).getByRole("form", { name: "Reserve" });
    expect(within(form).getByText("Bond 2027")).toBeInTheDocument();
    expect(within(form).queryByText("Crelan")).toBeNull();
    expect(within(form).queryByText("Spaarrekening")).toBeNull();
  });

  it("No save without a goal", async () => {
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    expect(within(sheet).getByRole("button", { name: "Save reserve" })).toBeDisabled();
  });

  it("Unmarking a reserve", async () => {
    categoriesApi.listCategories.mockResolvedValue([
      { ...CATEGORIES[0], is_reserve: true, reserve_goal_cents: 2000000, reserve_accounts: [{ id: 9, name: "Bond 2027" }] },
      ...CATEGORIES.slice(1),
    ]);
    const sheet = await open("Buffer");
    expect(within(sheet).getByText(/with Bond 2027/)).toBeInTheDocument();
    await userEvent.click(within(sheet).getByLabelText(/^Reserve/));
    expect(categoriesApi.updateCategory).toHaveBeenCalledWith(1, { is_reserve: false });
  });
});

describe("A reserve's row", () => {
  it("At its goal", async () => {
    show([buffer({ goal_cents: 2000000, total_cents: 2000000, below_cents: 0, accounts: [] })]);
    renderPage();
    await screen.findByRole("link", { name: /^Buffer/ });
    expect(row(1)).toHaveTextContent("€500 a month up to €10,000 · Reserve · €20,000 of €20,000");
    expect(within(row(1)).getByTestId("available")).toHaveTextContent("€10,000.00");
    expect(row(1)).not.toHaveTextContent("below goal");
  });

  it("Below its goal", async () => {
    show([buffer({ goal_cents: 2000000, total_cents: 1680000, below_cents: 320000, accounts: [] }, { available_cents: 680000 })]);
    renderPage();
    await screen.findByRole("link", { name: /^Buffer/ });
    const below = within(row(1)).getByText(/€3,200 below goal/);
    expect(below).toHaveClass("text-ink-secondary");
    expect(row(1)).toHaveTextContent("Reserve · €16,800 of €20,000");
  });
});

describe("Marking a category as saving", () => {
  it("Pension", async () => {
    const sheet = await open("Pension");
    await userEvent.click(within(sheet).getByLabelText(/^Counts as saving/));
    expect(categoriesApi.updateCategory).toHaveBeenCalledWith(2, { counts_as_saving: true });
    expect(await screen.findByText("Pension counts as saving now.")).toBeInTheDocument();
  });

  it("The mortgage payment category", async () => {
    const sheet = await open("Mortgage");
    expect(within(sheet).getByText("The principal of Mortgage's installments counts as saving.")).toBeInTheDocument();
    expect(within(sheet).queryByLabelText(/^Counts as saving/)).toBeNull();
  });
});
