import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { BudgetsPage } from "../pages/BudgetsPage";
import { ToastProvider } from "./ui/Toast";
import * as budgetsApi from "../api/budgets";
import * as categoriesApi from "../api/categories";
import * as reportsApi from "../api/reports";
import { formatMoney } from "../lib/money";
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
  return {
    ...actual,
    listCategories: vi.fn(),
    setCategoryLimit: vi.fn(),
    setCategoryBudget: vi.fn(),
    setCategoryBills: vi.fn(),
    addBillFromPayment: vi.fn(),
    removeCategoryBudget: vi.fn(),
    removeCategoryLimit: vi.fn(),
    getPotRemoval: vi.fn(),
    combineCategory: vi.fn(),
    getSplitPreview: vi.fn(),
    splitCategory: vi.fn(),
    saveCategorySheet: vi.fn(),
    getReserveDependents: vi.fn(),
  };
});

const limits = (defaultCents, overrides = 0, cap = null) => ({
  default_cents: defaultCents,
  cap_cents: cap,
  override_count: overrides,
  defaults: defaultCents == null ? [] : [{ from_month: null, limit_cents: defaultCents, cap_cents: cap }],
});

const GROCERIES_CAT = {
  id: 1, name: "Groceries", parent: null, budget_kind: "top_up", covers_subcategories: true, monthly_limits: limits(40000, 1),
  yearly_history: [],
};
const CLOTHING_CAT = {
  id: 3, name: "Clothing", parent: null, budget_kind: "yearly", monthly_limits: limits(null),
  yearly: { amount_cents: 120000, due: null }, yearly_history: [{ from_year: 2026, amount_cents: 120000, due: null }],
};
const MEDICAL_CAT = { id: 2, name: "Medical", parent: null, budget_kind: "top_up", monthly_limits: limits(15000), yearly_history: [] };
const GIFTS_CAT = { id: 5, name: "Gifts", parent: null, budget_kind: "manual", monthly_limits: limits(null), yearly_history: [] };
const STREAMING_CAT = {
  id: 7, name: "Streaming", parent: null, budget_kind: "bills", monthly_limits: limits(null), yearly_history: [],
  bills: [
    { id: 71, name: "Netflix", day: 5, amount_cents: 1799, from_month: "2026-09" },
    { id: 72, name: "Disney+", day: 8, amount_cents: 1199, from_month: "2026-09" },
    { id: 73, name: "Spotify", day: 21, amount_cents: 1099, from_month: "2026-09" },
  ],
};
const TAKEOUT_CAT = { id: 8, name: "Takeout", parent: 1, budget_kind: "manual", monthly_limits: limits(null), yearly_history: [] };
const SALARY_CAT = { id: 9, name: "Salary", parent: null, budget_kind: "income", monthly_limits: limits(null), yearly_history: [] };

function bill(id, name, day, cents, state, extra = {}) {
  return {
    id, name, day, due_date: `2026-11-${String(day).padStart(2, "0")}`, amount_cents: cents, state,
    paid_on: null, paid_cents: null, difference_cents: null, source: "manual", ...extra,
  };
}

const GROCERIES = pot(1, "Groceries", "top_up", {
  rule: { amount_cents: 40000 }, filled_cents: 20000, spent_cents: 28000, available_cents: 12000, proposal_cents: 20000,
  spenders: [{ category_id: 8, category_name: "Takeout", spent_cents: 5000 }],
});
const MEDICAL = pot(2, "Medical", "top_up", { rule: { amount_cents: 15000 }, available_cents: -12000, proposal_cents: 27000, below_proposal: true });
const CLOTHING = pot(3, "Clothing", "yearly", {
  rule: { amount_cents: 120000 }, filled_cents: 10000, available_cents: 60000, proposal_cents: 10000, filled_this_year_cents: 70000,
});
const GIFTS = pot(5, "Gifts", "manual", { available_cents: 2000 });
const STREAMING = pot(7, "Streaming", "bills", {
  rule: { payments_cents: 4097 }, filled_cents: 4097, spent_cents: 2998, available_cents: 1099, proposal_cents: 4097,
  paid_count: 2, unpaid_cents: 1099, review: false, extras: [],
  bills: [
    bill(71, "Netflix", 5, 1799, "paid", { paid_on: "2026-11-05", paid_cents: 1799 }),
    bill(72, "Disney+", 8, 1199, "paid", { paid_on: "2026-11-09", paid_cents: 1199 }),
    bill(73, "Spotify", 21, 1099, "due_soon"),
  ],
});

const CATEGORIES = [GROCERIES_CAT, MEDICAL_CAT, CLOTHING_CAT, GIFTS_CAT, STREAMING_CAT, TAKEOUT_CAT, SALARY_CAT];

function month(pots = [GROCERIES, MEDICAL, CLOTHING, GIFTS, STREAMING], fields = {}) {
  return {
    ...envelopes(pots, { start_month: "2026-09", month: "2026-11", headline: { to_assign_cents: 100000 }, ...fields }),
    income: [{ category_id: 9, category_name: "Salary", parent_id: null, in_cents: 420000 }],
  };
}

const CELL = {
  name: "Groceries", month: "2026-11", total_cents: -5000, accounts: ["Crelan"], uncategorized: false,
  rows: [
    {
      id: 5, date: "2026-11-12", payee: "Delhaize", amount_cents: -5000, account_id: 3, account_name: "Crelan",
      category: 1, category_label: "Groceries", split_amount_cents: null,
    },
  ],
};

function renderPage(path = "/budgets") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <Routes>
          <Route path="/budgets" element={<BudgetsPage />} />
          <Route path="/categories" element={<p>Category settings</p>} />
        </Routes>
      </ToastProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 10, 19));
  categoriesApi.listCategories.mockResolvedValue(CATEGORIES);
  budgetsApi.getEnvelopes.mockImplementation(async (m) => ({ ...month(), month: m }));
  budgetsApi.setFills.mockResolvedValue({});
  for (const fn of ["setCategoryLimit", "setCategoryBudget", "setCategoryBills", "addBillFromPayment", "removeCategoryBudget", "removeCategoryLimit", "saveCategorySheet"]) {
    categoriesApi[fn].mockResolvedValue({});
  }
  categoriesApi.getPotRemoval.mockResolvedValue({ fill_count: 3, override_count: 1, year_count: 0, bill_count: 0, balance_cents: 12000 });
  categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [] });
  reportsApi.getSpendingCell.mockResolvedValue(CELL);
});
afterEach(() => vi.useRealTimers());

async function openSheet(name) {
  if (!document.querySelector("section")) renderPage();
  if (name === "Salary") await userEvent.click(await screen.findByRole("button", { name: /Income \(/ }));
  // A row's sheet opens from its menu; its name opens its transactions.
  await userEvent.click(await screen.findByRole("button", { name: `${name} actions` }));
  await userEvent.click(screen.getByRole("menuitem", { name: `Open ${name}` }));
  return screen.findByRole("dialog");
}

async function openEditor(name) {
  const sheet = await openSheet(name);
  return within(sheet).findByRole("form", { name: `Rule for ${name}` });
}

async function setAmount(form, label, value) {
  const input = within(form).getByLabelText(label);
  await userEvent.clear(input);
  await userEvent.type(input, value);
}

const saveButton = () => screen.getByRole("button", { name: "Save" });
const save = () => userEvent.click(saveButton());

describe("The pot sheet", () => {
  it("shows the pot's figures and the viewed month's transactions", async () => {
    const sheet = await openSheet("Groceries");
    expect(within(sheet).getByText("Top up to €400")).toBeInTheDocument();
    expect(within(sheet).getByText("Filled").parentElement.parentElement).toHaveTextContent("€200");
    expect(within(sheet).getByText(/Proposal for November: €200/)).toBeInTheDocument();
    expect(within(sheet).getByText("Transactions in November 2026")).toBeInTheDocument();
    expect(await within(sheet).findByText("Delhaize")).toBeInTheDocument();
    expect(within(sheet).getByRole("link", { name: "Rename or move in Categories →" })).toHaveAttribute("href", "/categories");
  });

  it("A yearly budget shows the viewed month", async () => {
    const sheet = await openSheet("Clothing");
    expect(within(sheet).getByText("Filled €700 of €1,200 in 2026")).toBeInTheDocument();
    expect(within(sheet).getByText("Transactions in November 2026")).toBeInTheDocument();
  });

  it("offers Autofill for what is still to fill", async () => {
    budgetsApi.autofillPot.mockResolvedValue({ amount_cents: 27000, headline: null });
    const sheet = await openSheet("Medical");
    expect(within(sheet).getByText(/€270 still to fill for November/)).toBeInTheDocument();
    await userEvent.click(within(sheet).getByRole("button", { name: "Autofill" }));
    expect(budgetsApi.autofillPot).toHaveBeenCalledWith(2, "2026-11");
  });

  it("A covered subcategory says which pot it spends from", async () => {
    const sheet = await openSheet("Takeout");
    expect(within(sheet).getByText("Spends from Groceries")).toBeInTheDocument();
    expect(within(sheet).getByText(/Groceries holds the pot/)).toBeInTheDocument();
    expect(within(sheet).queryByRole("form")).toBeNull();
    await userEvent.click(within(sheet).getByRole("button", { name: "Open Groceries" }));
    expect(await screen.findByRole("dialog")).toHaveTextContent("Top up to €400");
  });

  it("An Income category goes to To assign", async () => {
    const sheet = await openSheet("Salary");
    expect(within(sheet).getByText("Income: €4,200 into To assign in November")).toBeInTheDocument();
    expect(within(sheet).getByLabelText("Rule")).toHaveValue("income");
    expect(within(sheet).queryByRole("button", { name: "Remove rule" })).toBeNull();
  });
});

describe("Editing a rule", () => {
  it("Set a limit from the sheet", async () => {
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "450");
    await save();

    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, {
      limit: { month: null, limit_cents: 45000, in_effect: "2026-11" },
    });
    expect(await screen.findByText("Pot updated.")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(document.querySelector('[data-pot="1"]')).toHaveClass("bg-accent/5");
  });

  it("Top up to Add each month switches without asking", async () => {
    const form = await openEditor("Medical");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "add_monthly");
    expect(within(form).getByLabelText("Amount")).toHaveValue("150");
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, { rule: { kind: "add_monthly", amount_cents: 15000 } });
  });

  it("Save up to needs a maximum at least the amount", async () => {
    const form = await openEditor("Medical");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "save_up");
    await setAmount(form, "Maximum", "100");
    expect(within(form).getByText("The maximum can't be below €150.")).toBeInTheDocument();
    expect(saveButton()).toBeDisabled();

    await setAmount(form, "Maximum", "1600");
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, { rule: { kind: "save_up", amount_cents: 15000, cap_cents: 160000 } });
  });

  it("Monthly to yearly asks first, and saves nothing on cancel", async () => {
    const form = await openEditor("Groceries");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "yearly");
    expect(within(form).getByLabelText("Amount")).toHaveValue("");
    await setAmount(form, "Amount", "1200");
    await save();

    const dialog = await screen.findByRole("dialog", { name: "Switch to Yearly?" });
    expect(dialog).toHaveTextContent(
      "Switching Groceries to Yearly removes the €400 monthly amount and 1 month amount. Its fills and balance stay.",
    );
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
    expect(within(form).getByLabelText("Amount")).toHaveValue("1200");
  });

  it("Yearly to monthly asks first", async () => {
    const form = await openEditor("Clothing");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "add_monthly");
    await setAmount(form, "Amount", "100");
    await save();
    expect(await screen.findByRole("dialog", { name: "Switch to Add each month?" })).toHaveTextContent(
      "removes its yearly amount and history",
    );
  });

  it("Nothing to drop", async () => {
    const form = await openEditor("Gifts");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "yearly");
    await setAmount(form, "Amount", "300");
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(5, { rule: { kind: "yearly", amount_cents: 30000 } });
  });

  it("By date takes a due date", async () => {
    const form = await openEditor("Clothing");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "target");
    await userEvent.type(within(form).getByLabelText("Due day"), "1");
    await userEvent.selectOptions(within(form).getByLabelText("Due month"), "11");
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(3, { rule: { kind: "target", amount_cents: 120000, due: "11-01" } });
  });

  it("No rule takes no amount", async () => {
    const form = await openEditor("Medical");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "manual");
    expect(within(form).getByText("Type in Filled, move money in, or let Fill all cover what it spent.")).toBeInTheDocument();
    await save();
    // Its €150 amount goes, so it asks first.
    const dialog = await screen.findByRole("dialog", { name: "Switch to No rule?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Switch to No rule" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, { rule: { kind: "manual" } });
  });

  it("turns Income into a pot", async () => {
    const form = await openEditor("Salary");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "top_up");
    await setAmount(form, "Amount", "40");
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(9, { rule: { kind: "top_up", amount_cents: 4000 } });
  });

  it("Making a pot Income", async () => {
    const form = await openEditor("Gifts");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "income");
    await save();
    const dialog = await screen.findByRole("dialog", { name: "Switch to Income?" });
    expect(dialog).toHaveTextContent("Making Gifts Income removes its 3 fills. €120 goes back to To assign.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Switch to Income" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(5, { rule: { kind: "income" } });
  });
});

describe("A month's own amount", () => {
  const DECEMBER = month([{ ...GROCERIES, rule: { amount_cents: 100000, own_month: true } }]);
  const GROCERIES_DEC = { ...GROCERIES_CAT, monthly_limits: limits(80000, 1) };

  beforeEach(() => {
    categoriesApi.listCategories.mockResolvedValue([GROCERIES_DEC, SALARY_CAT]);
    budgetsApi.getEnvelopes.mockResolvedValue({ ...DECEMBER, month: "2026-12" });
  });

  it("Use the default for a month", async () => {
    renderPage("/budgets?month=2026-12");
    const form = await openEditor("Groceries");
    expect(within(form).getByLabelText("Only for December")).toBeChecked();
    await userEvent.click(within(form).getByRole("button", { name: "Use default (€800)" }));
    expect(categoriesApi.removeCategoryLimit).toHaveBeenCalledWith(1, "2026-12");
    expect(await screen.findByText("Groceries tops up to €800 in December.")).toBeInTheDocument();
  });

  it("Undo Use default", async () => {
    renderPage("/budgets?month=2026-12");
    const form = await openEditor("Groceries");
    await userEvent.click(within(form).getByRole("button", { name: "Use default (€800)" }));
    await userEvent.click(await screen.findByRole("button", { name: "Undo" }));
    expect(categoriesApi.setCategoryLimit).toHaveBeenCalledWith(1, { month: "2026-12", limit_cents: 100000 });
  });

  it("No default to use", async () => {
    categoriesApi.listCategories.mockResolvedValue([{ ...GROCERIES_DEC, name: "Groceries", monthly_limits: limits(null, 1) }, SALARY_CAT]);
    renderPage("/budgets?month=2026-12");
    const form = await openEditor("Groceries");
    expect(within(form).getByRole("button", { name: "Remove December's amount" })).toBeInTheDocument();
  });

  it("changes that month, not the default", async () => {
    renderPage("/budgets?month=2026-12");
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "1100");
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, { limit: { month: "2026-12", limit_cents: 110000 } });
  });
});

describe("Removing a rule", () => {
  it("Confirm the removal", async () => {
    const form = await openEditor("Groceries");
    await userEvent.click(within(form).getByRole("button", { name: "Remove rule" }));
    const dialog = await screen.findByRole("dialog", { name: "Remove Groceries's rule?" });
    expect(dialog).toHaveTextContent(
      "The €400 amount and 1 month amount will be removed. Its fills and balance stay, and it becomes a pot without a rule.",
    );
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(categoriesApi.removeCategoryBudget).not.toHaveBeenCalled();
  });

  it("Nothing to list", async () => {
    categoriesApi.listCategories.mockResolvedValue([...CATEGORIES.filter((c) => c.id !== 7), { ...STREAMING_CAT, bills: [] }]);
    const sheet = await openSheet("Streaming");
    await userEvent.click(within(sheet).getByRole("button", { name: "Remove rule" }));
    expect(categoriesApi.removeCategoryBudget).toHaveBeenCalledWith(7);
    expect(await screen.findByText("Streaming has no rule now.")).toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: "Undo" }));
    expect(categoriesApi.setCategoryBudget).toHaveBeenCalledWith(7, { kind: "bills" });
  });

  it("Remove rule while editing", async () => {
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "450");
    expect(within(form).getByRole("button", { name: "Remove rule" })).toBeDisabled();
    expect(within(form).getByText("Save or cancel your changes first.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(within(form).getByRole("button", { name: "Remove rule" })).toBeEnabled();
  });

  it("Nothing to remove", async () => {
    const form = await openEditor("Gifts");
    expect(within(form).queryByRole("button", { name: "Remove rule" })).toBeNull();
  });

  it("Remove a budget from the sheet", async () => {
    budgetsApi.getEnvelopes
      .mockResolvedValueOnce(month())
      .mockResolvedValue(month([{ ...GROCERIES, kind: "manual", rule: { amount_cents: null } }, MEDICAL]));
    const form = await openEditor("Groceries");
    await userEvent.click(within(form).getByRole("button", { name: "Remove rule" }));
    await userEvent.click(
      within(await screen.findByRole("dialog", { name: "Remove Groceries's rule?" })).getByRole("button", { name: "Remove rule" }),
    );

    expect(categoriesApi.removeCategoryBudget).toHaveBeenCalledWith(1);
    expect(await screen.findByText("Groceries has no rule now.")).toBeInTheDocument();
    const row = document.querySelector('[data-pot="1"]');
    await waitFor(() => expect(row).toHaveTextContent("No rule"));
    expect(row).toHaveClass("bg-accent/5");
  });
});

describe("Covering subcategories", () => {
  const HOME_CAT = { id: 11, name: "Home", parent: null, budget_kind: "manual", covers_subcategories: true, monthly_limits: limits(null), yearly_history: [] };
  const PLANTS_CAT = { id: 12, name: "Plants", parent: 11, budget_kind: "manual", monthly_limits: limits(null), yearly_history: [] };

  it("Splitting from the sheet", async () => {
    categoriesApi.listCategories.mockResolvedValue([HOME_CAT, PLANTS_CAT]);
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([pot(11, "Home", "manual", { spenders: [{ category_id: 12, category_name: "Plants", spent_cents: 1800 }] })]),
    );
    categoriesApi.getSplitPreview.mockResolvedValue({
      pots: [
        { category_id: 11, category_name: "Home", balance_cents: 5000 },
        { category_id: 12, category_name: "Plants", balance_cents: -1800 },
      ],
    });
    categoriesApi.splitCategory.mockResolvedValue({});
    const sheet = await openSheet("Home");
    await userEvent.click(within(sheet).getByRole("button", { name: "Split into subcategory pots" }));
    const dialog = await screen.findByRole("dialog", { name: "Split Home?" });
    const balances = within(dialog).getByRole("list", { name: "Balances after splitting" });
    expect(balances).toHaveTextContent(/Plants.*−?-?€18/);
    await userEvent.click(within(dialog).getByRole("button", { name: "Split" }));
    expect(categoriesApi.splitCategory).toHaveBeenCalledWith(11);
    expect(await screen.findByText("Home's subcategories have their own pots now.")).toBeInTheDocument();
  });

  it("Making one pot", async () => {
    categoriesApi.listCategories.mockResolvedValue([{ ...HOME_CAT, covers_subcategories: false }, PLANTS_CAT]);
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([pot(11, "Home", "manual", { groups: true }), pot(12, "Plants", "manual", { parent_id: 11 })]),
    );
    categoriesApi.combineCategory.mockResolvedValue({});
    const sheet = await openSheet("Home");
    await userEvent.click(within(sheet).getByRole("button", { name: "Make one pot for Home" }));
    expect(categoriesApi.combineCategory).toHaveBeenCalledWith(11);
  });
});

describe("A Bills pot", () => {
  it("Two of three paid", async () => {
    renderPage();
    expect(await screen.findByText(/^2 of 3 paid · Spotify due (21 Nov|Nov 21)$/)).toBeInTheDocument();
  });

  it("All paid", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([{ ...STREAMING, paid_count: 3, bills: STREAMING.bills.map((b) => ({ ...b, state: "paid" })) }]),
    );
    renderPage();
    expect(await screen.findByText("All paid")).toBeInTheDocument();
  });

  it("A missed bill", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([{ ...STREAMING, bills: [...STREAMING.bills.slice(0, 2), { ...STREAMING.bills[2], state: "missed" }] }]),
    );
    renderPage();
    expect(await screen.findByText("2 of 3 paid · Spotify missed")).toBeInTheDocument();
  });

  it("A Bills sheet stays short", async () => {
    const sheet = await openSheet("Streaming");
    const list = within(sheet).getByRole("list", { name: "This month's bills" });
    const lines = within(list).getAllByRole("listitem").map((li) => li.textContent);
    expect(lines[0]).toMatch(/Netflix.*Paid/);
    expect(lines[2]).toMatch(/Spotify.*In 2 days/);
    expect(within(sheet).queryByRole("form")).toBeNull();
    const toggle = await within(sheet).findByRole("button", { name: /1 transactions in November 2026/ });
    expect(within(sheet).queryByText("Delhaize")).toBeNull();
    await userEvent.click(toggle);
    expect(within(sheet).getByText("Delhaize")).toBeInTheDocument();
  });

  it("Add a bill", async () => {
    const sheet = await openSheet("Streaming");
    await userEvent.click(within(sheet).getByRole("button", { name: "Edit bills" }));
    const form = within(sheet).getByRole("form", { name: "Rule for Streaming" });
    await userEvent.click(within(form).getByRole("button", { name: "Add bill" }));
    const last = (label) => within(form).getAllByLabelText(label).at(-1);
    await userEvent.type(last("Day"), "21");
    await userEvent.type(last("Name"), "Apple TV");
    await userEvent.type(last("Amount"), "9.99");
    expect(form).toHaveTextContent(`${formatMoney(5096)} a month`);
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(7, {
      month: "2026-11",
      bills: [
        { id: 71, name: "Netflix", day: 5, amount_cents: 1799 },
        { id: 72, name: "Disney+", day: 8, amount_cents: 1199 },
        { id: 73, name: "Spotify", day: 21, amount_cents: 1099 },
        { name: "Apple TV", day: 21, amount_cents: 999 },
      ],
    });
  });

  it("Monthly to Bills asks first", async () => {
    const form = await openEditor("Groceries");
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "bills");
    await userEvent.type(within(form).getByLabelText("Day"), "1");
    await userEvent.type(within(form).getByLabelText("Name"), "Weekly box");
    await userEvent.type(within(form).getAllByLabelText("Amount").at(-1), "60");
    await save();
    const dialog = await screen.findByRole("dialog", { name: "Switch to Bills?" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Switch to Bills" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, {
      rule: { kind: "bills" },
      month: "2026-11",
      bills: [{ name: "Weekly box", day: 1, amount_cents: 6000 }],
    });
  });

  it("removes a Bills pot next to Edit bills", async () => {
    const sheet = await openSheet("Streaming");
    await userEvent.click(within(sheet).getByRole("button", { name: "Remove rule" }));
    expect(await screen.findByRole("dialog", { name: "Remove Streaming's rule?" })).toHaveTextContent(
      "Its 3 bills will be removed. Its fills and balance stay",
    );
  });

  it("A loan category has no prompts", async () => {
    categoriesApi.listCategories.mockResolvedValue([
      ...CATEGORIES,
      { ...STREAMING_CAT, id: 6, name: "Mortgage", bills: [], loans: [{ account_id: 4, name: "House A" }] },
    ]);
    budgetsApi.getEnvelopes.mockResolvedValue(
      month([
        pot(6, "Mortgage", "bills", {
          loan: true, paid_count: 0, review: false, extras: [], rule: { payments_cents: 105000 },
          bills: [{ ...bill("loan-4-12", "House A", 7, 105000, "not_seen"), source: "loan", loan_account_id: 4 }],
        }),
      ]),
    );
    const sheet = await openSheet("Mortgage");
    expect(within(sheet).getByText(/Set by 1 loan/)).toBeInTheDocument();
    expect(within(sheet).queryByRole("button", { name: "Edit bills" })).toBeNull();
    expect(within(within(sheet).getByRole("list", { name: "This month's bills" })).getByRole("link", { name: /House A/ })).toHaveAttribute(
      "href",
      "/transactions/4/schedule",
    );
  });
});

describe("One Save for the budget sheet", () => {
  const saving = (sheet) => within(sheet).getByRole("checkbox", { name: /^Counts as saving/ });
  const noBar = () => {
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
  };

  it("Nothing changed", async () => {
    await openSheet("Groceries");
    noBar();
  });

  it("Two changes, one Save", async () => {
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "450");
    await userEvent.click(saving(screen.getByRole("dialog")));
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledTimes(1);
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(1, {
      limit: { month: null, limit_cents: 45000, in_effect: "2026-11" },
      counts_as_saving: true,
    });
    expect(await screen.findByText("Groceries is updated.")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("A toggle waits for Save, and Cancel puts it back", async () => {
    const sheet = await openSheet("Groceries");
    await userEvent.click(saving(sheet));
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(saving(sheet)).not.toBeChecked();
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
    expect(sheet).toBeInTheDocument();
    noBar();
  });

  it("Changed back by hand", async () => {
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "450");
    expect(saveButton()).toBeEnabled();
    await setAmount(form, "Amount", "400.00");
    noBar();
  });

  it("Enter in a field saves", async () => {
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "450{Enter}");
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledTimes(1);
  });

  it("A category that spends from its parent's pot saves its toggle", async () => {
    const sheet = await openSheet("Takeout");
    await userEvent.click(saving(sheet));
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(8, { counts_as_saving: true });
  });

  it("One part is refused", async () => {
    categoriesApi.saveCategorySheet.mockRejectedValue(
      Object.assign(new Error("Bad request"), { data: { counts_as_saving: ["Income can't count as saving."] } }),
    );
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "450");
    const sheet = screen.getByRole("dialog");
    await userEvent.click(saving(sheet));
    await save();
    expect(await screen.findByText("Income can't count as saving.")).toBeInTheDocument();
    expect(within(form).getByLabelText("Amount")).toHaveValue("450");
    expect(saving(sheet)).toBeChecked();
    expect(saveButton()).toBeEnabled();
  });

  it("says what is wrong with a bill", async () => {
    categoriesApi.saveCategorySheet.mockRejectedValue(
      Object.assign(new Error("Bad request"), { data: { bills: [{}, { name: "A bill needs a name." }] } }),
    );
    const sheet = await openSheet("Streaming");
    await userEvent.click(saving(sheet));
    await save();
    expect(await screen.findByText("A bill needs a name.")).toBeInTheDocument();
  });

  it("asks everything in one dialog", async () => {
    categoriesApi.listCategories.mockResolvedValue([
      { ...MEDICAL_CAT, is_reserve: true },
      ...CATEGORIES.filter((c) => c.id !== 2),
    ]);
    categoriesApi.getReserveDependents.mockResolvedValue({ dependents: [{ category_id: 1, category_name: "Groceries" }] });
    const form = await openEditor("Medical");
    await userEvent.click(screen.getByRole("checkbox", { name: /^Buffer/ }));
    await userEvent.selectOptions(within(form).getByLabelText("Rule"), "manual");
    await save();
    const dialog = await screen.findByRole("dialog", { name: "Save the changes to Medical?" });
    expect(dialog).toHaveTextContent("Groceries will no longer fill less; its condition is removed.");
    expect(dialog).toHaveTextContent("Switching Medical to No rule removes the €150 monthly amount.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(2, { rule: { kind: "manual" }, is_reserve: false });
  });
});

describe("Unsaved changes in the budget sheet", () => {
  const ASK = { name: "Discard your changes to Groceries?" };
  async function change() {
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "450");
    return form;
  }

  it("Closing by accident, and keep editing", async () => {
    const form = await change();
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    const ask = await screen.findByRole("dialog", ASK);
    await userEvent.click(within(ask).getByRole("button", { name: "Keep editing" }));
    expect(within(form).getByLabelText("Amount")).toHaveValue("450");
  });

  it("Discard", async () => {
    await change();
    await userEvent.keyboard("{Escape}");
    await userEvent.click(within(await screen.findByRole("dialog", ASK)).getByRole("button", { name: "Discard" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(categoriesApi.saveCategorySheet).not.toHaveBeenCalled();
    expect(within(await openEditor("Groceries")).getByLabelText("Amount")).toHaveValue("400");
  });

  it("Following a link", async () => {
    await change();
    await userEvent.click(screen.getByRole("link", { name: "Rename or move in Categories →" }));
    const ask = await screen.findByRole("dialog", ASK);
    expect(screen.queryByText("Category settings")).toBeNull();
    await userEvent.click(within(ask).getByRole("button", { name: "Discard" }));
    expect(await screen.findByText("Category settings")).toBeInTheDocument();
  });

  it("Opening another category's sheet", async () => {
    const sheet = await openSheet("Takeout");
    await userEvent.click(within(sheet).getByRole("checkbox", { name: /^Counts as saving/ }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Open Groceries" }));
    const ask = await screen.findByRole("dialog", { name: "Discard your changes to Takeout?" });
    await userEvent.click(within(ask).getByRole("button", { name: "Discard" }));
    expect(await screen.findByRole("form", { name: "Rule for Groceries" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
  });

  it("Only looking", async () => {
    await openSheet("Groceries");
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("Separate actions next to unsaved changes", () => {
  it("Autofill while editing", async () => {
    budgetsApi.autofillPot.mockResolvedValue({ amount_cents: 27000, headline: null });
    const form = await openEditor("Medical");
    await setAmount(form, "Amount", "175");
    await userEvent.click(screen.getByRole("button", { name: "Autofill" }));
    expect(budgetsApi.autofillPot).toHaveBeenCalledWith(2, "2026-11");
    expect(within(form).getByLabelText("Amount")).toHaveValue("175");
    expect(saveButton()).toBeEnabled();
  });

  it("Use default waits", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue({
      ...month([{ ...GROCERIES, rule: { amount_cents: 100000, own_month: true } }]),
      month: "2026-12",
    });
    renderPage("/budgets?month=2026-12");
    const form = await openEditor("Groceries");
    await setAmount(form, "Amount", "900");
    expect(within(form).getByRole("button", { name: "Use default (€400)" })).toBeDisabled();
  });

  const REVIEW = { ...STREAMING, review: true, extras: [{ id: 90, date: "2026-11-12", payee: "Apple", amount_cents: 999 }] };

  it("Cancel editing bills", async () => {
    const sheet = await openSheet("Streaming");
    await userEvent.click(within(sheet).getByRole("button", { name: "Edit bills" }));
    expect(saveButton()).toBeDisabled();
    const amount = within(sheet).getAllByLabelText("Amount")[0];
    await userEvent.clear(amount);
    await userEvent.type(amount, "19.99");
    expect(saveButton()).toBeEnabled();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(within(sheet).queryByRole("form")).toBeNull();
    expect(within(sheet).getByRole("list", { name: "This month's bills" })).toHaveTextContent(formatMoney(1799));
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
  });

  it("Bills and a toggle together", async () => {
    const sheet = await openSheet("Streaming");
    await userEvent.click(within(sheet).getByRole("checkbox", { name: /^Counts as saving/ }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Edit bills" }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Remove Netflix" }));
    await save();
    expect(categoriesApi.saveCategorySheet).toHaveBeenCalledWith(7, {
      month: "2026-11",
      bills: [
        { id: 72, name: "Disney+", day: 8, amount_cents: 1199 },
        { id: 73, name: "Spotify", day: 21, amount_cents: 1099 },
      ],
      counts_as_saving: true,
    });
  });

  it("To review waits", async () => {
    budgetsApi.getEnvelopes.mockResolvedValue(month([REVIEW]));
    const sheet = await openSheet("Streaming");
    expect(within(sheet).getByRole("region", { name: "To review" })).toBeInTheDocument();
    await userEvent.click(within(sheet).getByRole("button", { name: "Edit bills" }));
    expect(within(sheet).queryByRole("region", { name: "To review" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(within(sheet).getByRole("region", { name: "To review" })).toBeInTheDocument();
  });

  it("A bill added from To review is in the list to edit, and a toggle stays", async () => {
    budgetsApi.getEnvelopes.mockResolvedValueOnce(month([REVIEW])).mockResolvedValue(
      month([{ ...STREAMING, bills: [...STREAMING.bills, bill(74, "Apple", 12, 999, "paid", { paid_on: "2026-11-12", paid_cents: 999 })] }]),
    );
    const sheet = await openSheet("Streaming");
    await userEvent.click(within(sheet).getByRole("checkbox", { name: /^Counts as saving/ }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Add as bill" }));
    await userEvent.click(within(sheet).getByRole("button", { name: "Add" }));
    await waitFor(() => expect(within(sheet).queryByRole("region", { name: "To review" })).toBeNull());
    expect(within(sheet).getByRole("checkbox", { name: /^Counts as saving/ })).toBeChecked();
    await userEvent.click(within(sheet).getByRole("button", { name: "Edit bills" }));
    expect(within(sheet).getAllByLabelText("Name").map((i) => i.value)).toContain("Apple");
  });

  it("Buffer on a Bills pot opens the editor, and off closes it", async () => {
    const sheet = await openSheet("Streaming");
    const buffer = within(sheet).getByRole("checkbox", { name: /^Buffer/ });
    await userEvent.click(buffer);
    expect(within(sheet).getByLabelText("Rule")).toHaveValue("save_up");
    await userEvent.click(buffer);
    expect(within(sheet).queryByRole("form")).toBeNull();
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
  });

  it("Splitting waits", async () => {
    categoriesApi.listCategories.mockResolvedValue([
      { ...GIFTS_CAT, covers_subcategories: true },
      { ...TAKEOUT_CAT, id: 12, name: "Cards", parent: 5 },
    ]);
    budgetsApi.getEnvelopes.mockResolvedValue(month([GIFTS]));
    const sheet = await openSheet("Gifts");
    await userEvent.click(within(sheet).getByRole("checkbox", { name: /^Counts as saving/ }));
    expect(within(sheet).getByRole("button", { name: "Split into subcategory pots" })).toBeDisabled();
  });
});
