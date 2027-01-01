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

// Buffers and saving marks in the budget sheet, and a buffer's row - see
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
    saveCategorySheet: vi.fn(),
    getReserveDependents: vi.fn().mockResolvedValue({ dependents: [] }),
  };
});
const CATEGORIES = [
  { id: 1, name: "Emergency budget", parent: null, budget_kind: "save_up", is_reserve: false, loans: [] },
  { id: 2, name: "Pension", parent: null, budget_kind: "add_monthly", counts_as_saving: false, loans: [] },
  { id: 3, name: "Mortgage", parent: null, budget_kind: "bills", loans: [{ account_id: 11, name: "Mortgage" }] },
  { id: 4, name: "Gifts", parent: null, budget_kind: "manual", loans: [] },
];

function buffer(reserve = null, fields = {}) {
  return pot(1, "Emergency budget", "save_up", {
    rule: { amount_cents: 50000, cap_cents: 1000000 },
    available_cents: 1000000,
    reserve,
    ...fields,
  });
}

const PENSION = pot(2, "Pension", "add_monthly", { rule: { amount_cents: 15000 } });
const MORTGAGE = pot(3, "Mortgage", "bills", { loan: true, bills: [] });
const GIFTS = pot(4, "Gifts", "manual", {});
const TOGGLE = { name: /^Buffer/ };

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

const save = () => userEvent.click(screen.getByRole("button", { name: "Save" }));
const row = (id) => document.querySelector(`[data-pot="${id}"]`);

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2027, 0, 14));
  categoriesApi.listCategories.mockResolvedValue(CATEGORIES);
  categoriesApi.updateCategory.mockResolvedValue({});
  categoriesApi.saveCategorySheet.mockResolvedValue({});
  reportsApi.getSpendingCell.mockResolvedValue({ rows: [] });
  show([buffer(), PENSION, MORTGAGE, GIFTS]);
});
afterEach(() => vi.useRealTimers());

describe("Marking a buffer in the budget sheet", () => {
  it("Marking the emergency budget", async () => {
    const sheet = await open("Emergency budget");
    await userEvent.click(within(sheet).getByRole("checkbox", TOGGLE));
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, { is_reserve: true });
    expect(await screen.findByText("Emergency budget is a buffer now.")).toBeInTheDocument();
  });

  it("Says what a buffer is", async () => {
    const sheet = await open("Emergency budget");
    expect(within(sheet).getByText(/Money kept aside, not to spend/)).toBeInTheDocument();
    expect(within(sheet).queryByLabelText("Goal")).toBeNull();
  });

  it("A pot without a maximum", async () => {
    const sheet = await open("Gifts");
    await userEvent.click(within(sheet).getByRole("checkbox", TOGGLE));
    expect(within(sheet).getByLabelText("Rule")).toHaveValue("save_up");
    await userEvent.type(within(sheet).getByLabelText("Amount"), "0");
    await userEvent.type(within(sheet).getByLabelText("Maximum"), "2000");
    await userEvent.click(within(sheet).getByRole("button", { name: "Save" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(4, {
      rule: { kind: "save_up", amount_cents: 0, cap_cents: 200000 },
      is_reserve: true,
    });
    expect(await screen.findByText("Gifts is a buffer now.")).toBeInTheDocument();
  });

  it("Turning it off again before saving", async () => {
    const sheet = await open("Gifts");
    const toggle = within(sheet).getByRole("checkbox", TOGGLE);
    await userEvent.click(toggle);
    await userEvent.click(toggle);
    expect(within(sheet).getByLabelText("Rule")).toHaveValue("manual");
    expect(within(sheet).queryByRole("button", { name: "Save" })).toBeNull();
  });

  it("Unmarking a buffer", async () => {
    categoriesApi.listCategories.mockResolvedValue([{ ...CATEGORIES[0], is_reserve: true }, ...CATEGORIES.slice(1)]);
    const sheet = await open("Emergency budget");
    await userEvent.click(within(sheet).getByRole("checkbox", TOGGLE));
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, { is_reserve: false });
    expect(await screen.findByText("Emergency budget is no longer a buffer.")).toBeInTheDocument();
  });

  it("A buffer keeps a rule with a maximum", async () => {
    categoriesApi.listCategories.mockResolvedValue([{ ...CATEGORIES[0], is_reserve: true }, ...CATEGORIES.slice(1)]);
    const sheet = await open("Emergency budget");
    expect(within(sheet).queryByRole("button", { name: /Remove rule/ })).toBeNull();
    await userEvent.selectOptions(within(sheet).getByLabelText("Rule"), "add_monthly");
    expect(within(sheet).getByText(/Unmark it as a buffer first/)).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Save" })).toBeDisabled();

    // Unmark and switch in one go.
    await userEvent.click(within(sheet).getByRole("checkbox", TOGGLE));
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, {
      rule: { kind: "add_monthly", amount_cents: 50000 },
      is_reserve: false,
    });
    expect(await screen.findByText("Emergency budget is updated.")).toBeInTheDocument();
  });
});

describe("A buffer's row", () => {
  it("At its goal", async () => {
    show([buffer({ goal_cents: 1000000, total_cents: 1000000, below_cents: 0 })]);
    renderPage();
    await screen.findByRole("link", { name: /^Emergency budget/ });
    expect(within(row(1)).getByText("Buffer")).toBeInTheDocument();
    expect(row(1)).toHaveTextContent("€500 a month up to €10,000");
    expect(within(row(1)).getByTestId("available")).toHaveTextContent("€10,000.00");
    expect(row(1)).not.toHaveTextContent("below goal");
  });

  it("Below its goal", async () => {
    show([buffer({ goal_cents: 1000000, total_cents: 680000, below_cents: 320000 }, { available_cents: 680000 })]);
    renderPage();
    await screen.findByRole("link", { name: /^Emergency budget/ });
    expect(within(row(1)).getByText("€3,200 below goal")).toHaveClass("text-ink-secondary");
  });
});

describe("Marking a category as saving", () => {
  it("Pension", async () => {
    const sheet = await open("Pension");
    await userEvent.click(within(sheet).getByLabelText(/^Counts as saving/));
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, { counts_as_saving: true });
    expect(await screen.findByText("Pension counts as saving now.")).toBeInTheDocument();
  });

  it("The mortgage payment category", async () => {
    const sheet = await open("Mortgage");
    expect(within(sheet).getByText("The principal of Mortgage's installments counts as saving.")).toBeInTheDocument();
    expect(within(sheet).queryByLabelText(/^Counts as saving/)).toBeNull();
  });
});
