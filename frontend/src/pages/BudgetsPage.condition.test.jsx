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

// Fill less while a buffer is below its goal: the line in the rule editor, the
// row's caption and label and the warning before unmarking a buffer - see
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
    getReserveDependents: vi.fn(),
  };
});
vi.mock("../accounts/AccountsContext", async () => {
  const actual = await vi.importActual("../accounts/AccountsContext");
  return { ...actual, useAccounts: () => ({ accounts: [], loaded: true }) };
});

const BUFFER = { id: 1, name: "Buffer", parent: null, budget_kind: "save_up", is_reserve: true, loans: [] };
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

const save = () => userEvent.click(screen.getByRole("button", { name: "Save" }));
const row = (id) => document.querySelector(`[data-pot="${id}"]`);
const ADD = { name: /Fill less while a buffer is below its goal/ };
const BUFFER_TOGGLE = { name: /^Buffer/ };

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2027, 0, 14));
  categoriesApi.listCategories.mockResolvedValue([BUFFER, SPENDING, STREAMING]);
  categoriesApi.updateCategory.mockResolvedValue({});
  categoriesApi.saveCategorySheet.mockResolvedValue({});
  categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [] });
  reportsApi.getSpendingCell.mockResolvedValue({ rows: [] });
  show([pot(1, "Buffer", "save_up", { rule: { amount_cents: 50000, cap_cents: 1000000 } }), spending(), pot(3, "Streaming", "bills", { bills: [] })]);
});
afterEach(() => vi.useRealTimers());

describe("Editing a condition in the rule editor", () => {
  it("Adding the condition", async () => {
    const sheet = await open("Spending money");
    await userEvent.click(within(sheet).getByRole("button", ADD));
    expect(within(sheet).getByRole("combobox", { name: "Buffer" })).toHaveDisplayValue("Buffer");
    expect(within(sheet).getByLabelText("Fill")).toHaveDisplayValue("Half");
    await userEvent.click(within(sheet).getByRole("button", { name: "Save" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, {
      rule: { kind: "top_up", condition: { reserve_id: 1, percent: 50 } },
    });
  });

  it("A custom percentage", async () => {
    const sheet = await open("Spending money");
    await userEvent.click(within(sheet).getByRole("button", ADD));
    await userEvent.selectOptions(within(sheet).getByLabelText("Fill"), "custom");
    await userEvent.type(within(sheet).getByLabelText("Percentage"), "75");
    await userEvent.click(within(sheet).getByRole("button", { name: "Save" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, {
      rule: { kind: "top_up", condition: { reserve_id: 1, percent: 75 } },
    });
  });

  it("A percentage from 0 to 99", async () => {
    const sheet = await open("Spending money");
    await userEvent.click(within(sheet).getByRole("button", ADD));
    await userEvent.selectOptions(within(sheet).getByLabelText("Fill"), "custom");
    await userEvent.type(within(sheet).getByLabelText("Percentage"), "100");
    await userEvent.click(within(sheet).getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Give a percentage from 0 to 99.")).toBeInTheDocument();
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
  });

  it("Removing it", async () => {
    categoriesApi.listCategories.mockResolvedValue([BUFFER, { ...SPENDING, condition: HALVED }, STREAMING]);
    const sheet = await open("Spending money");
    expect(within(sheet).getByLabelText("Fill")).toHaveDisplayValue("Half");
    await userEvent.click(within(sheet).getByRole("button", { name: "Remove the condition" }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Save" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, { rule: { kind: "top_up", condition: null } });
  });

  it("Kept when only the amount changes", async () => {
    categoriesApi.listCategories.mockResolvedValue([BUFFER, { ...SPENDING, condition: HALVED }, STREAMING]);
    const sheet = await open("Spending money");
    const amount = within(sheet).getByLabelText("Amount");
    await userEvent.clear(amount);
    await userEvent.type(amount, "500");
    await userEvent.click(within(sheet).getByRole("button", { name: "Save" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, {
      limit: { month: null, limit_cents: 50000, in_effect: "2027-01" },
    });
  });

  it("No other buffer", async () => {
    categoriesApi.listCategories.mockResolvedValue([{ ...BUFFER, is_reserve: false }, SPENDING, STREAMING]);
    const sheet = await open("Spending money");
    expect(within(sheet).queryByRole("button", ADD)).toBeNull();
  });

  it("Not offered on bills", async () => {
    const sheet = await open("Streaming");
    expect(within(sheet).queryByRole("button", ADD)).toBeNull();
  });

  it("A buffer can't pick itself", async () => {
    const sheet = await open("Buffer");
    expect(within(sheet).queryByRole("button", ADD)).toBeNull();
  });
});

describe("A conditioned pot's caption and label", () => {
  it("Halved", async () => {
    show([spending({ condition: { ...HALVED, holds: true, amount_cents: 20000 } })]);
    renderPage();
    await screen.findByRole("button", { name: "Spending money actions" });
    expect(row(2)).toHaveTextContent("Top up to €400 · halved while Buffer is below goal");
    expect(within(row(2)).getByText("Halved")).toHaveClass("text-ink-secondary");
  });

  it("Not halved", async () => {
    show([spending({ condition: { ...HALVED, holds: false } })]);
    renderPage();
    await screen.findByRole("button", { name: "Spending money actions" });
    expect(row(2)).toHaveTextContent("Top up to €400 · halved while Buffer is below goal");
    expect(within(row(2)).queryByText("Halved")).toBeNull();
  });

  it("Paused", async () => {
    show([
      pot(4, "Hobbies", "add_monthly", {
        rule: { amount_cents: 10000, condition: { ...HALVED, percent: 0, holds: true, amount_cents: 0 } },
      }),
    ]);
    renderPage();
    await screen.findByRole("button", { name: "Hobbies actions" });
    expect(row(4)).toHaveTextContent("Adds €100 a month · paused while Buffer is below goal");
    expect(within(row(4)).getByText("Paused")).toBeInTheDocument();
  });

  it("The sheet's proposal line", async () => {
    show([
      pot(2, "Spending money", "top_up", {
        rule: { amount_cents: 40000, condition: { ...HALVED, holds: true, amount_cents: 20000 } },
        proposal_cents: 20000,
        filled_cents: 20000,
      }),
    ]);
    categoriesApi.listCategories.mockResolvedValue([BUFFER, { ...SPENDING, condition: HALVED }, STREAMING]);
    const sheet = await open("Spending money");
    expect(within(sheet).getByText(/Proposal for January: €200 \(halved\)/)).toBeInTheDocument();
  });
});

describe("A buffer making pots fill less in Needs a look", () => {
  it("Opens the buffer's sheet", async () => {
    budgetsApi.getEnvelopes.mockImplementation(async (m) => ({
      ...envelopes([pot(1, "Buffer", "save_up", { rule: { amount_cents: 50000, cap_cents: 1000000 } }), spending()], {
        attention: {
          buffers_holding: [
            {
              category_id: 1,
              category_name: "Buffer",
              below_cents: 300000,
              pots: [{ category_id: 2, category_name: "Spending money", percent: 50 }],
            },
          ],
        },
      }),
      month: m,
    }));
    renderPage();
    const look = await screen.findByRole("heading", { name: "Needs a look" });
    const item = within(look.parentElement).getByRole("button", { name: /Buffer €3,000 below goal/ });
    expect(item).toHaveTextContent("Spending money halved");
    await userEvent.click(item);
    expect(await screen.findByRole("dialog")).toHaveTextContent("Buffer");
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

describe("Unmarking a buffer that others depend on", () => {
  it("Two pots depend on Buffer", async () => {
    categoriesApi.getReserveDependents.mockResolvedValue({
      dependents: [
        { category_id: 4, category_name: "Hobbies" },
        { category_id: 2, category_name: "Spending money" },
      ],
    });
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByRole("checkbox", BUFFER_TOGGLE));
    await save();
    const dialog = await screen.findByRole("dialog", { name: "Unmark Buffer?" });
    expect(within(dialog).getByText("Hobbies and Spending money will no longer fill less; their condition is removed.")).toBeInTheDocument();
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Unmark" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, { is_reserve: false });
  });

  it("One pot depends on Buffer", async () => {
    categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [{ category_id: 2, category_name: "Spending money" }] });
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByRole("checkbox", BUFFER_TOGGLE));
    await save();
    const dialog = await screen.findByRole("dialog", { name: "Unmark Buffer?" });
    expect(within(dialog).getByText("Spending money will no longer fill less; its condition is removed.")).toBeInTheDocument();
  });

  it("Cancel keeps the buffer", async () => {
    categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [{ category_id: 2, category_name: "Spending money" }] });
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByRole("checkbox", BUFFER_TOGGLE));
    await save();
    const dialog = await screen.findByRole("dialog", { name: "Unmark Buffer?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
  });

  it("Stops when it can't tell who depends on it", async () => {
    categoriesApi.getReserveDependents.mockRejectedValue(new Error("Offline"));
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByRole("checkbox", BUFFER_TOGGLE));
    await save();
    expect(await screen.findByText("Offline")).toBeInTheDocument();
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
    expect(within(sheet).getByRole("checkbox", BUFFER_TOGGLE)).not.toBeChecked();
  });

  it("Without dependents it unmarks straight away", async () => {
    const sheet = await open("Buffer");
    await userEvent.click(within(sheet).getByRole("checkbox", BUFFER_TOGGLE));
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, { is_reserve: false });
  });
});
