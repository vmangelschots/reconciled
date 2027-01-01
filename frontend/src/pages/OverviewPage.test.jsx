import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { OverviewPage } from "./OverviewPage";
import { ToastProvider } from "../components/ui/Toast";
import { AccountsProvider } from "../accounts/AccountsContext";
import * as accountsApi from "../api/accounts";
import * as overviewApi from "../api/overview";
import * as reportsApi from "../api/reports";
import * as tabsApi from "../api/tabs";
import { formatMoney, formatMoneyWhole } from "../lib/money";
import { formatDayMonth } from "../lib/yearlyBudgets";
import { linkedBankSync, resetBankSync, setBankSync } from "../test/bankSyncMock";

vi.mock("../bankSync/BankSyncContext", () => import("../test/bankSyncMock"));
vi.mock("../api/accounts", () => ({ listAccounts: vi.fn() }));
vi.mock("../api/overview", () => ({ getOverview: vi.fn() }));
vi.mock("../api/reports", () => ({
  getCategorySpending: vi.fn(),
  getEverydayBalance: vi.fn(),
  getNetWorth: vi.fn(),
}));
vi.mock("../api/tabs", () => ({ listTabs: vi.fn() }));

const JOINT = { id: 1, name: "Joint", current_balance_cents: 348217, archived: false };
const SAVINGS = { id: 2, name: "Savings", current_balance_cents: 1000000, archived: false };

// whole euros, as the tiles show them
const eur = (cents) => formatMoney(cents).replace(/[.,]00$/, "");

function overview(overrides = {}) {
  const base = {
    month: "2026-10",
    balance_cents: 348200,
    accounts: [{ id: 1, name: "Joint", balance_cents: 348200, last_import_date: "2026-10-22" }],
    in_out: { in_cents: 240000, out_cents: 119000 },
    envelopes: {
      started: true,
      start_month: "2026-01",
      to_assign_cents: 124000,
      shortfall_cents: 0,
      waiting_cents: 0,
      filled_cents: 313000,
      spent_cents: 241000,
      uncategorized_cents: 21300,
    },
    attention: { review_count: 0, uncategorized_count: 0, shortfall: null, below_zero: [], by_date: [], bills: [] },
    recent: [],
  };
  return {
    ...base,
    ...overrides,
    envelopes: { ...base.envelopes, ...overrides.envelopes },
    attention: { ...base.attention, ...overrides.attention },

  };
}

function spending(month) {
  return {
    month,
    categories: [{ category_id: 1, name: `Groceries ${month}`, spent_cents: 5000, direct_cents: 5000, subcategories: [] }],
    uncategorized_cents: 0,
  };
}

function Where() {
  const location = useLocation();
  return <p data-testid="where">{location.pathname + location.search}</p>;
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <ToastProvider>
        <AccountsProvider>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="*" element={<Where />} />
          </Routes>
        </AccountsProvider>
      </ToastProvider>
    </MemoryRouter>,
  );
}

function panel(name) {
  return screen.getByRole("region", { name });
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 9, 24, 12)); // 24 October 2026, local time
  vi.clearAllMocks();
  window.localStorage.clear();
  accountsApi.listAccounts.mockResolvedValue([JOINT]);
  overviewApi.getOverview.mockResolvedValue(overview());
  reportsApi.getEverydayBalance.mockResolvedValue({
    tier: "everyday",
    current: false,
    end: "2026-09-30",
    points: [],
    projection: null,
    lowest: null,
  });
  reportsApi.getNetWorth.mockResolvedValue({ months: [] });
  reportsApi.getCategorySpending.mockImplementation((month) => Promise.resolve(spending(month)));
  tabsApi.listTabs.mockResolvedValue([]);
});

afterEach(() => {
  vi.useRealTimers();
});

describe("Overview month", () => {
  it("opens on this month for all accounts, with no account picker", async () => {
    accountsApi.listAccounts.mockResolvedValue([JOINT, SAVINGS]);
    renderPage();

    expect(await screen.findByText(/^Oct(ober)? 2026$/)).toBeInTheDocument();
    await waitFor(() => expect(overviewApi.getOverview).toHaveBeenCalledWith("2026-10"));
    expect(reportsApi.getCategorySpending).toHaveBeenCalledWith("2026-10");
    expect(screen.getByRole("button", { name: "Next month" })).toBeDisabled();
    expect(screen.queryByRole("combobox", { name: "Account" })).toBeNull();
  });

  it("points to Accounts when there are none", async () => {
    accountsApi.listAccounts.mockResolvedValue([]);
    renderPage();

    expect(await screen.findByText("Welcome. Let's set up your budget.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Add your accounts" })).toHaveAttribute("href", "/accounts");
    expect(overviewApi.getOverview).not.toHaveBeenCalled();
  });

  it("welcomes a household that has accounts but no transactions yet", async () => {
    overviewApi.getOverview.mockResolvedValue({ has_transactions: false });
    renderPage();

    expect(await screen.findByText("Welcome. Let's set up your budget.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Connect your bank/ })).toHaveAttribute("href", "/settings#bank-connections");
    expect(screen.getByRole("link", { name: /Import a file/ })).toHaveAttribute("href", "/import");
    expect(screen.getByRole("link", { name: /Restore a backup/ })).toHaveAttribute("href", "/settings#backup");
  });

  it("offers Import in the header", async () => {
    renderPage();

    expect(await screen.findByRole("link", { name: "Import" })).toHaveAttribute("href", "/import");
  });
});

describe("Accounts tile", () => {
  const TWO = [
    { id: 1, name: "Revolut", balance_cents: 214000, last_import_date: "2026-10-21" },
    { id: 2, name: "Crelan", balance_cents: 134200, last_import_date: "2026-10-12" },
  ];

  it("lists each account with its balance and import freshness", async () => {
    overviewApi.getOverview.mockResolvedValue(overview({ accounts: TWO, balance_cents: 348200 }));
    renderPage();
    const tile = await screen.findByRole("region", { name: "Accounts" });

    const rows = await within(tile).findAllByRole("link");
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringMatching(new RegExp(`Revolut.*imported 3 days ago.*${eur(214000)}`)),
      expect.stringMatching(new RegExp(`Crelan.*imported 12 days ago.*${eur(134200)}`)),
    ]);
    expect(within(rows[0]).getByText("imported 3 days ago")).not.toHaveClass("text-warning");
    expect(within(rows[1]).getByText("imported 12 days ago")).toHaveClass("text-warning");
    expect(rows.map((r) => r.getAttribute("href"))).toEqual(["/transactions/1", "/transactions/2"]);
  });

  it("says when an account was never imported", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({ accounts: [{ id: 3, name: "Savings", balance_cents: 0, last_import_date: null }] }),
    );
    renderPage();
    const tile = await screen.findByRole("region", { name: "Accounts" });

    expect(await within(tile).findByText("No imports yet")).toHaveClass("text-warning");
  });
});

describe("Balance tile", () => {
  it("shows the balance and this month's change", async () => {
    renderPage();
    const tile = await screen.findByRole("region", { name: "Balance summary" });

    await waitFor(() => expect(tile).toHaveTextContent(eur(348200)));
    expect(within(tile).getByText(/this month/)).toHaveTextContent(`+${eur(121000)} this month`);
    expect(within(tile).getByText(/this month/)).toHaveClass("text-positive");
  });

  it("labels a past month", async () => {
    overviewApi.getOverview.mockImplementation((month) =>
      Promise.resolve(month === "2026-09" ? overview({ in_out: { in_cents: 240000, out_cents: 210000 } }) : overview()),
    );
    renderPage();
    await screen.findByText(/this month/);

    await userEvent.click(screen.getByRole("button", { name: "Previous month" }));

    const tile = panel("Balance summary");
    expect(await within(tile).findByText(/in September/)).toHaveTextContent(`+${eur(30000)} in September`);
    expect(within(tile).getByText("· Today")).toBeInTheDocument();
  });
});

describe("Everyday money and net worth", () => {
  const HOUSE = { id: 3, name: "House", account_type: "property", balance_cents: 29500000, last_import_date: null };
  const tiered = (tiers, rest = {}) =>
    overview({
      tiers,
      everyday_cents: tiers.find((t) => t.tier === "everyday")?.balance_cents ?? 0,
      balance_cents: tiers.reduce((sum, t) => sum + t.balance_cents, 0),
      ...rest,
    });

  it("leads with everyday money and lists the other tiers and net worth", async () => {
    overviewApi.getOverview.mockResolvedValue(
      tiered([
        { tier: "everyday", balance_cents: 120000 },
        { tier: "savings", balance_cents: 228200 },
        { tier: "property", balance_cents: 29500000 },
      ]),
    );
    renderPage();
    const tile = await screen.findByRole("region", { name: "Balance summary" });

    await waitFor(() => expect(within(tile).getByText("Everyday")).toBeInTheDocument());
    expect(within(tile).getByText(eur(120000))).toHaveClass("text-2xl");
    expect(within(tile).getByText(/this month/)).toHaveTextContent(`+${eur(121000)} this month`);
    const lines = within(tile)
      .getAllByRole("term")
      .map((dt) => `${dt.textContent} ${dt.nextElementSibling.textContent}`);
    expect(lines).toEqual([`Savings ${eur(228200)}`, `Property ${eur(29500000)}`, `Net worth ${eur(29848200)}`]);
  });

  it("adds loans last, in the normal colour, and lowers net worth", async () => {
    overviewApi.getOverview.mockResolvedValue(
      tiered([
        { tier: "everyday", balance_cents: 120000 },
        { tier: "savings", balance_cents: 228200 },
        { tier: "property", balance_cents: 29500000 },
        { tier: "loans", balance_cents: -18734000 },
      ]),
    );
    renderPage();
    const tile = await screen.findByRole("region", { name: "Balance summary" });

    const loans = await within(tile).findByText("Loans");
    expect(loans.nextElementSibling).toHaveTextContent(eur(-18734000));
    expect(loans.nextElementSibling).toHaveClass("text-ink-primary");
    expect(loans.nextElementSibling).not.toHaveClass("text-critical");
    const terms = within(tile).getAllByRole("term").map((dt) => dt.textContent);
    expect(terms.slice(-2)).toEqual(["Loans", "Net worth"]);
    expect(within(tile).getByText("Net worth").nextElementSibling).toHaveTextContent(eur(11114200));
  });

  it("stays a plain balance with only everyday accounts", async () => {
    overviewApi.getOverview.mockResolvedValue(tiered([{ tier: "everyday", balance_cents: 348200 }]));
    renderPage();
    const tile = await screen.findByRole("region", { name: "Balance summary" });

    await waitFor(() => expect(tile).toHaveTextContent(eur(348200)));
    expect(within(tile).getByText("Balance")).toBeInTheDocument();
    expect(within(tile).queryByText("Net worth")).toBeNull();
  });

  it("says when a valued account's value was set, never as a warning", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        accounts: [
          { id: 1, name: "Revolut", account_type: "checking", balance_cents: 0, last_import_date: "2026-10-22" },
          { ...HOUSE, last_value_date: "2026-10-01" },
          { id: 4, name: "Mortgage", account_type: "loan", balance_cents: 0, last_import_date: null },
        ],
      }),
    );
    renderPage();
    const tile = await screen.findByRole("region", { name: "Accounts" });

    const valueSet = await within(tile).findByText(`value set ${formatDayMonth("2026-10-01")}`);
    expect(valueSet).not.toHaveClass("text-warning");
    expect(within(tile).getByText("No value set")).not.toHaveClass("text-warning");
  });

  it("never reminds about importing into a house", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        accounts: [
          { id: 1, name: "Revolut", account_type: "checking", balance_cents: 0, last_import_date: "2026-10-22" },
          HOUSE,
        ],
      }),
    );
    renderPage();

    expect(await screen.findByText("Everything is in order.")).toBeInTheDocument();
    expect(screen.queryByText(/last import|not imported|no imports yet/)).toBeNull();
  });
});

describe("Envelopes tile", () => {
  it("A normal month", async () => {
    renderPage();
    const tile = await screen.findByRole("region", { name: "Envelopes" });
    await waitFor(() => expect(tile).toHaveTextContent(`${eur(124000)} to assign`));
    expect(tile).toHaveTextContent(`${eur(313000)} filled · ${eur(241000)} spent`);
    expect(within(tile).getByRole("link", { name: "Budgets →" })).toHaveAttribute("href", "/budgets?month=2026-10");
    expect(tile).not.toHaveTextContent("short");
  });

  it("Short", async () => {
    overviewApi.getOverview.mockResolvedValue(overview({ envelopes: { to_assign_cents: -20000, shortfall_cents: 32000 } }));
    renderPage();
    const tile = await screen.findByRole("region", { name: "Envelopes" });
    await waitFor(() => expect(within(tile).getByTestId("tile-to-assign")).toHaveTextContent(eur(-20000)));
    expect(within(tile).getByTestId("tile-to-assign").closest(".text-critical")).not.toBeNull();
    expect(tile).toHaveTextContent(`${eur(32000)} short`);
  });

  it("Waiting for a category", async () => {
    overviewApi.getOverview.mockResolvedValue(overview({ envelopes: { waiting_cents: 8500 } }));
    renderPage();
    const tile = await screen.findByRole("region", { name: "Envelopes" });
    expect(await within(tile).findByRole("link", { name: `${eur(8500)} waiting for a category →` })).toHaveAttribute(
      "href",
      "/review",
    );
  });

  it("Not started yet", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({ envelopes: { started: false, start_month: null, spent_cents: 286000 } }),
    );
    renderPage();
    const tile = await screen.findByRole("region", { name: "Envelopes" });
    expect(await within(tile).findByRole("link", { name: /Start envelopes/ })).toHaveAttribute("href", "/budgets");
    expect(tile).toHaveTextContent(eur(286000));
  });
});

describe("Needs attention", () => {
  it("Buffer money falling, after a lasting shortfall", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        attention: {
          review_count: 0,
          uncategorized_count: 0,
          shortfall: { amount_cents: 31000, months: 2 },
          free_falling: { amount_cents: 150000, months: 3 },
          below_zero: [{ category_id: 5, category_name: "Medical", below_cents: 12000 }],
          by_date: [],
          bills: [],
        },
      }),
    );
    renderPage();
    const attention = await screen.findByRole("region", { name: "Needs attention" });
    const link = await within(attention).findByRole("link", { name: /Buffer money down €1,500 in 3 months/ });
    expect(link).toHaveAttribute("href", "/reports?view=liquidity");
    const texts = within(attention).getAllByRole("link").map((l) => l.textContent);
    expect(texts.findIndex((t) => t.startsWith("Buffer money"))).toBe(texts.findIndex((t) => t.startsWith("Short")) + 1);
  });

  it("Buffer money falling without a shortfall", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        attention: {
          review_count: 0,
          uncategorized_count: 0,
          shortfall: null,
          free_falling: { amount_cents: 150000, months: 3 },
          below_zero: [],
          by_date: [],
          bills: [],
        },
      }),
    );
    renderPage();
    const attention = await screen.findByRole("region", { name: "Needs attention" });
    expect(await within(attention).findByRole("link", { name: /Buffer money down €1,500 in 3 months/ })).toBeInTheDocument();
  });

  it("A buffer making pots fill less, after buffer money falling", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        attention: {
          review_count: 0,
          uncategorized_count: 0,
          shortfall: { amount_cents: 31000, months: 2 },
          free_falling: { amount_cents: 150000, months: 3 },
          buffers_holding: [
            {
              category_id: 9,
              category_name: "Emergency budget",
              below_cents: 300000,
              pots: [
                { category_id: 4, category_name: "Hobbies", percent: 0 },
                { category_id: 2, category_name: "Spending money", percent: 50 },
              ],
            },
          ],
          below_zero: [],
          by_date: [],
          bills: [],
        },
      }),
    );
    renderPage();
    const attention = await screen.findByRole("region", { name: "Needs attention" });
    const link = await within(attention).findByRole("link", { name: /Emergency budget €3,000 below goal/ });
    expect(link).toHaveTextContent("Emergency budget €3,000 below goal");
    expect(link).toHaveTextContent("Hobbies paused, Spending money halved");
    expect(link.getAttribute("href")).toMatch(/^\/budgets\?month=\d{4}-\d{2}&category=9$/);
    const texts = within(attention).getAllByRole("link").map((l) => l.textContent);
    expect(texts.findIndex((t) => t.startsWith("Emergency budget"))).toBe(
      texts.findIndex((t) => t.startsWith("Buffer money")) + 1,
    );
  });

  it("Everything that needs attention", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date(2026, 9, 24));
    overviewApi.getOverview.mockResolvedValue(
      overview({
        accounts: [{ id: 2, name: "Crelan", balance_cents: 0, last_import_date: "2026-10-12" }],
        attention: {
          review_count: 12,
          uncategorized_count: 4,
          shortfall: { amount_cents: 31000, months: 2 },
          below_zero: [{ category_id: 5, category_name: "Medical", below_cents: 12000 }],
          by_date: [{ category_id: 8, category_name: "Property tax", short_cents: 8000, due_date: "2026-11-01", days: 8 }],
          missed_loans: [
            {
              account_id: 4, name: "Mortgage", date: "2026-10-02", installment: 23, term_months: 300,
              payment_cents: 94422, paid_from_name: "Crelan",
            },
          ],
        },
      }),
    );
    renderPage();
    const attention = await screen.findByRole("region", { name: "Needs attention" });

    await waitFor(() => expect(within(attention).getAllByRole("link")).toHaveLength(7));
    const links = within(attention).getAllByRole("link");
    expect(links.map((l) => l.textContent.split(/(?<=[a-z%)])(?=[A-Z€])/)[0])).toEqual([
      "12 guesses to review",
      `4 uncategorized (${eur(21300)} this month)`,
      `Short ${eur(31000)} for 2 months`,
      `Medical ${eur(12000)} below zero`,
      `Property tax ${eur(8000)} short, due in 8 days`,
      `Mortgage: payment of ${formatDayMonth("2026-10-02")} not seen`,
      "Crelan: last import 12 days ago",
    ]);
    expect(links[2]).toHaveAttribute("href", "/budgets?month=2026-10");
    expect(links[3]).toHaveAttribute("href", "/budgets?month=2026-10");
    vi.useRealTimers();
  });

  it("A missed bill after the yearly warnings", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        attention: {
          by_date: [{ category_id: 8, category_name: "Car tax", short_cents: 5000, due_date: "2026-12-05", days: 7 }],
          bills: [
            {
              category_id: 7, category_name: "Streaming", parent_name: null, bill_id: 73, name: "Spotify",
              due_date: "2026-10-21", amount_cents: 1099,
            },
          ],
        },
      }),
    );
    renderPage();
    const attention = await screen.findByRole("region", { name: "Needs attention" });
    await waitFor(() => expect(within(attention).getAllByRole("link")).toHaveLength(2));
    const links = within(attention).getAllByRole("link");
    expect(links[0]).toHaveTextContent(`Car tax ${eur(5000)} short, due in 7 days`);
    expect(links[1]).toHaveTextContent("Spotify missed");
    expect(links[1]).toHaveTextContent(`Streaming · due ${formatDayMonth("2026-10-21")} · ${formatMoneyWhole(1099)}`);
  });

  it("Category items open the right month", async () => {
    overviewApi.getOverview.mockImplementation((month) =>
      Promise.resolve(
        overview({
          attention: {
            below_zero: month === "2026-09" ? [{ category_id: 5, category_name: "Medical", below_cents: 3000 }] : [],
          },
        }),
      ),
    );
    renderPage();
    await screen.findByText("Everything is in order.");
    await userEvent.click(screen.getByRole("button", { name: "Previous month" }));

    await userEvent.click(await screen.findByRole("link", { name: /Medical .* below zero/ }));

    expect(screen.getByTestId("where")).toHaveTextContent("/budgets?month=2026-09");
  });

  it("Nothing to do", async () => {
    renderPage();

    expect(await screen.findByText("Everything is in order.")).toBeInTheDocument();
  });

  it("reminds about one stale account by name, several by count, and none when fresh", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({ accounts: [{ id: 1, name: "Joint", balance_cents: 0, last_import_date: null }] }),
    );
    const { unmount } = renderPage();
    expect(await screen.findByRole("link", { name: /Joint: no imports yet/ })).toHaveAttribute(
      "href",
      "/import?account=1",
    );
    unmount();

    overviewApi.getOverview.mockResolvedValue(
      overview({
        accounts: [
          { id: 1, name: "Revolut", balance_cents: 0, last_import_date: "2026-10-15" },
          { id: 2, name: "Crelan", balance_cents: 0, last_import_date: null },
        ],
      }),
    );
    const second = renderPage();
    expect(await screen.findByRole("link", { name: /2 accounts not imported this week/ })).toHaveAttribute(
      "href",
      "/import?account=2",
    );
    second.unmount();

    overviewApi.getOverview.mockResolvedValue(overview());
    renderPage();
    await screen.findByText("Everything is in order.");
    expect(screen.queryByText(/last import|not imported/)).toBeNull();
  });
});

describe("Recent transactions", () => {
  const row = (fields) => ({ category_label: null, is_tab: false, transfer_account_name: null, part_count: 0, ...fields });

  it("lists rows across accounts with their account, and a transfer once", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        accounts: [
          { id: 1, name: "Revolut", balance_cents: 0, last_import_date: "2026-10-22" },
          { id: 2, name: "Crelan", balance_cents: 0, last_import_date: "2026-10-22" },
        ],
        recent: [
          row({ id: 1, date: "2026-10-23", payee: "SALARY", amount_cents: 240000, account_name: "Crelan", category_label: "Income" }),
          row({ id: 2, date: "2026-10-22", payee: "Pizzeria", amount_cents: -6000, account_name: "Revolut", part_count: 2 }),
          row({ id: 3, date: "2026-10-21", payee: "To savings", amount_cents: -50000, account_name: "Revolut", transfer_account_name: "Crelan" }),
        ],
      }),
    );
    renderPage();
    const recent = await screen.findByRole("region", { name: "Recent transactions" });

    const rows = await within(recent).findAllByRole("listitem");
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringMatching(/SALARY.*Income.*\+€2,400\.00.*Crelan/),
      expect.stringMatching(/Pizzeria.*Split · 2.*Revolut/),
      expect.stringMatching(/Revolut → Crelan.*Transfer.*€500\.00$/),
    ]);
    expect(rows[2].textContent).not.toMatch(/[-+]€500/);
    expect(within(recent).getByRole("link", { name: /View all/ })).toHaveAttribute("href", "/transactions");
  });

  it("leaves out account names with a single account", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({ recent: [row({ id: 1, date: "2026-10-23", payee: "SALARY", amount_cents: 240000, account_name: "Joint" })] }),
    );
    renderPage();
    const recent = await screen.findByRole("region", { name: "Recent transactions" });

    const [only] = await within(recent).findAllByRole("listitem");
    expect(only.textContent).not.toMatch(/Joint/);
  });

  it("shows a covered entry with Paid by its tab, linking to the tab, even with one account", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        recent: [
          row({
            id: 7, date: "2026-10-23", payee: "Sushi Palace", amount_cents: -1500, account_name: "Paid by Sarah",
            paid_by_tab: 11, category_label: "Takeout",
          }),
        ],
      }),
    );
    renderPage();
    const recent = await screen.findByRole("region", { name: "Recent transactions" });

    const link = await within(recent).findByRole("link", { name: /Sushi Palace/ });
    expect(link).toHaveAttribute("href", "/tabs/11");
    expect(link.textContent).toMatch(/Sushi Palace.*Takeout.*-€15\.00.*Paid by Sarah/);
  });
});

describe("Spending by category view", () => {
  const legendFor = (month) => screen.findByRole("list", { name: `Spending share per category in ${month}` });

  it("opens in bars on a first visit", async () => {
    renderPage();
    expect(await screen.findByRole("list", { name: "Spending per category in October 2026" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Bars" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Pie" })).toHaveAttribute("aria-pressed", "false");
  });

  it("switches to the pie", async () => {
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Pie" }));

    const legend = await legendFor("October 2026");
    expect(within(legend).getByText("Groceries 2026-10")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Spending per category in October 2026" })).not.toBeInTheDocument();
  });

  it("remembers the pie the next time the overview opens", async () => {
    const { unmount } = renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Pie" }));
    unmount();

    renderPage();
    expect(await legendFor("October 2026")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Pie" })).toHaveAttribute("aria-pressed", "true");
  });

  it("shows the same table under the pie", async () => {
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Pie" }));
    const spendingPanel = panel("Spending by category");

    await userEvent.click(within(spendingPanel).getByRole("button", { name: "Table" }));

    const table = within(spendingPanel).getByRole("table");
    expect(within(table).getByRole("columnheader", { name: "Spent" })).toBeInTheDocument();
    expect(within(table).getByText("Groceries 2026-10")).toBeInTheDocument();
  });

  it("goes back to all categories when the month changes", async () => {
    reportsApi.getCategorySpending.mockImplementation((month) =>
      Promise.resolve({
        month,
        categories: [
          {
            category_id: 1,
            name: "Food",
            spent_cents: 9000,
            direct_cents: 1000,
            subcategories: [{ category_id: 2, name: "Lunch", spent_cents: 8000 }],
          },
        ],
        uncategorized_cents: 0,
      }),
    );
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Pie" }));
    await userEvent.click(within(await legendFor("October 2026")).getByRole("button", { name: /Food/ }));
    expect(screen.getByRole("button", { name: "← All categories" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Previous month" }));

    const legend = await legendFor("September 2026");
    expect(within(legend).getByText("Food")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "← All categories" })).not.toBeInTheDocument();
  });
});

describe("Charts and tabs", () => {
  it("the charts follow the page's month", async () => {
    renderPage();
    expect(await screen.findByText("Groceries 2026-10")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Previous month" }));

    expect(await screen.findByText("Groceries 2026-09")).toBeInTheDocument();
    expect(reportsApi.getCategorySpending).toHaveBeenLastCalledWith("2026-09");
    expect(reportsApi.getEverydayBalance).toHaveBeenLastCalledWith("2026-09");
  });

  it("leaves In vs out to Reports", async () => {
    renderPage();
    await screen.findByText("Groceries 2026-10");
    expect(screen.queryByRole("region", { name: "In vs out" })).toBeNull();
  });

  it("shows open tabs, and nothing when there are none", async () => {
    tabsApi.listTabs.mockResolvedValue([
      { id: 11, name: "Jan", group_name: "Tabs", balance_cents: 3000, open_since: "2026-10-03", row_count: 1 },
    ]);
    const { unmount } = renderPage();
    const tabs = await screen.findByRole("region", { name: "Open tabs" });
    expect(within(tabs).getByRole("link", { name: /Jan owes you/ })).toHaveAttribute("href", "/tabs/11");
    unmount();

    tabsApi.listTabs.mockResolvedValue([]);
    renderPage();
    await screen.findByText("Everything is in order.");
    expect(screen.queryByRole("region", { name: "Open tabs" })).toBeNull();
  });

  it("keeps the other panels when one fails", async () => {
    reportsApi.getCategorySpending.mockRejectedValue(new Error("Server exploded"));
    renderPage();

    expect(await screen.findByText("Couldn't load spending per category.")).toBeInTheDocument();
    expect(await screen.findByText("Everything is in order.")).toBeInTheDocument();
  });

  it("shows a loading placeholder per panel", async () => {
    reportsApi.getNetWorth.mockReturnValue(new Promise(() => {}));
    renderPage();

    await screen.findByText("Groceries 2026-10");
    expect(within(panel("Net worth")).getByTestId("panel-loading")).toBeInTheDocument();
  });
});

describe("OverviewPage balance history", () => {
  const TIERS = [
    { tier: "everyday", balance_cents: 120000 },
    { tier: "savings", balance_cents: 228200 },
  ];

  function matchWide(wide) {
    window.matchMedia = (query) => ({
      matches: wide && query.includes("1024"),
      addEventListener: () => {},
      removeEventListener: () => {},
    });
  }

  afterEach(() => {
    delete window.matchMedia;
  });

  it("shows the net worth change under the figure", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({ tiers: TIERS, everyday_cents: 120000, net_worth_change_cents: 124000 }),
    );
    renderPage();
    expect(await screen.findByText("+€1,240 this month")).toHaveClass("text-positive");
  });

  it("names a past month and doesn't alarm on a fall", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({ tiers: TIERS, everyday_cents: 120000, net_worth_change_cents: -30000 }),
    );
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Previous month" }));
    const change = await screen.findByText(/^-€300 in /);
    expect(change).toHaveClass("text-ink-secondary");
  });

  it("shows no change without an earlier month end", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({ tiers: TIERS, everyday_cents: 120000, net_worth_change_cents: null }),
    );
    renderPage();
    await screen.findByText("Net worth");
    expect(screen.queryByText(/this month$/, { selector: ".num" })).not.toBeInTheDocument();
  });

  it("keeps the other panels when the net worth chart fails", async () => {
    reportsApi.getNetWorth.mockRejectedValue(new Error("boom"));
    renderPage();
    expect(await screen.findByText("Couldn't load net worth.")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Balance" })).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Spending by category" })).toBeInTheDocument();
  });

  it("puts net worth after attention on a wide screen with no tabs", async () => {
    matchWide(true);
    renderPage();
    const attention = await screen.findByRole("heading", { name: "Needs attention" });
    const worth = await screen.findByRole("heading", { name: "Net worth" });
    expect(attention.closest("section").parentElement).toBe(worth.closest("section").parentElement);
  });

  it("puts net worth after recent transactions on a phone", async () => {
    matchWide(false);
    renderPage();
    const recent = await screen.findByRole("heading", { name: "Recent transactions" });
    const worth = await screen.findByRole("heading", { name: "Net worth" });
    expect(recent.compareDocumentPosition(worth) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(recent.closest("section").parentElement).toBe(worth.closest("section").parentElement);
  });
});

describe("bank sync in needs attention", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date(2026, 9, 24, 12) });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  async function attentionLink(name) {
    return (await screen.findByText(name)).closest("a");
  }

  it("warns before a consent ends and after", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        attention: {
          ...overview().attention,
          reconnect: [
            { bank_name: "Crelan", days_left: 12, ended: false },
            { bank_name: "Revolut", days_left: -3, ended: true },
          ],
        },
      }),
    );
    renderPage();
    expect(await attentionLink("Reconnect Crelan: 12 days left")).toHaveAttribute("href", "/settings");
    expect(await screen.findByText("Reconnect Revolut: sync stopped 3 days ago")).toBeInTheDocument();
  });

  it("opens Settings for a linked account that stopped syncing", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        accounts: [{ id: 1, name: "Crelan", balance_cents: 0, last_import_date: "2026-10-12", bank_linked: true }],
      }),
    );
    renderPage();
    expect(await attentionLink("Crelan: last sync 12 days ago")).toHaveAttribute("href", "/settings");
  });

  it("says when bank sync stopped on a bad key, once", async () => {
    overviewApi.getOverview.mockResolvedValue(overview({ attention: { ...overview().attention, bank_sync_stopped: true } }));
    renderPage();

    expect(await screen.findByText("Bank sync stopped: check your Enable Banking key")).toBeInTheDocument();
  });

  it("leaves an ended connection to the reconnect line", async () => {
    overviewApi.getOverview.mockResolvedValue(
      overview({
        accounts: [
          { id: 1, name: "Crelan", balance_cents: 0, last_import_date: "2026-10-12", bank_linked: true, bank_ended: true },
        ],
      }),
    );
    renderPage();
    await screen.findByText("Needs attention");
    expect(screen.queryByText(/last sync/)).not.toBeInTheDocument();
  });
});

describe("Overview bank sync", () => {
  beforeEach(() => resetBankSync());

  it("shows no sync status without linked bank accounts", async () => {
    renderPage();
    await waitFor(() => expect(overviewApi.getOverview).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: /Bank sync/ })).not.toBeInTheDocument();
  });

  it("shows the sync status beside Import and reloads every panel when a sync ends", async () => {
    setBankSync(linkedBankSync());
    renderPage();
    expect(await screen.findByText("Groceries 2026-10")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Bank sync/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import" })).toBeInTheDocument();
    const calls = (api) => api.mock.calls.length;
    // The overview only loads once the accounts have, so it can come last.
    await waitFor(() => expect(overviewApi.getOverview).toHaveBeenCalled());
    const before = [overviewApi.getOverview, reportsApi.getCategorySpending, reportsApi.getNetWorth, tabsApi.listTabs].map(calls);

    act(() => setBankSync(linkedBankSync(1)));
    expect(screen.getByText("Groceries 2026-10")).toBeInTheDocument();
    await waitFor(() =>
      expect([overviewApi.getOverview, reportsApi.getCategorySpending, reportsApi.getNetWorth, tabsApi.listTabs].map(calls)).toEqual(
        before.map((n) => n + 1),
      ),
    );
  });
});
