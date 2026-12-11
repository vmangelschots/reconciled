import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { TransactionsIndex, TransactionsPage } from "./TransactionsPage";
import { AccountsProvider } from "../accounts/AccountsContext";
import { ToastProvider } from "../components/ui/Toast";
import * as accountsApi from "../api/accounts";
import * as categoriesApi from "../api/categories";
import * as transactionsApi from "../api/transactions";

// The All accounts ledger - see specs/transactions, "All accounts ledger"
// and "What the All accounts ledger offers".

function Where() {
  const location = useLocation();
  return <p data-testid="where">{location.pathname + location.search}</p>;
}

function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <AccountsProvider>
          <Routes>
            <Route path="/transactions" element={<TransactionsIndex />} />
            <Route path="/transactions/all" element={<TransactionsPage all />} />
            <Route path="/transactions/:accountId" element={<TransactionsPage />} />
            <Route path="*" element={<Where />} />
          </Routes>
        </AccountsProvider>
      </ToastProvider>
    </MemoryRouter>,
  );
}

vi.mock("../bankSync/BankSyncContext", () => import("../test/bankSyncMock"));
vi.mock("../api/accounts", async () => {
  const actual = await vi.importActual("../api/accounts");
  return { ...actual, listAccounts: vi.fn(), getAccount: vi.fn() };
});
vi.mock("../api/categories", async () => {
  const actual = await vi.importActual("../api/categories");
  return { ...actual, listCategories: vi.fn(), createCategory: vi.fn() };
});
vi.mock("../api/transactions", async () => {
  const actual = await vi.importActual("../api/transactions");
  return { ...actual, listTransactions: vi.fn(), updateTransaction: vi.fn(), getReviewCount: vi.fn() };
});

const ACCOUNTS = [
  { id: 1, name: "Crelan", account_type: "checking" },
  { id: 2, name: "Revolut", account_type: "checking" },
];
const CATEGORIES = [
  { id: 1, name: "Groceries", parent: null },
  { id: 2, name: "Household", parent: null },
];
const ROWS = [
  { id: 11, account: 2, account_name: "Revolut", date: "2026-12-09", payee: "Delhaize", category: 1, amount_cents: -2500 },
  { id: 12, account: 1, account_name: "Crelan", date: "2026-12-03", payee: "Colruyt", category: 1, amount_cents: -4000 },
];

async function findTable() {
  return within(await screen.findByRole("table", {}, { timeout: 5000 }));
}

function rowOf(payee) {
  return within(within(screen.getByRole("table")).getByText(payee).closest("tr"));
}

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  accountsApi.listAccounts.mockResolvedValue(ACCOUNTS);
  categoriesApi.listCategories.mockResolvedValue(CATEGORIES);
  transactionsApi.listTransactions.mockResolvedValue(ROWS);
});

describe("All accounts ledger", () => {
  it("lists every account's rows, each naming its account", async () => {
    renderAt("/transactions/all");
    const table = await findTable();

    expect(screen.getByText("All accounts")).toBeInTheDocument();
    expect(table.getByRole("columnheader", { name: "Account" })).toBeInTheDocument();
    expect(rowOf("Delhaize").getAllByRole("link", { name: "Revolut" })[0]).toHaveAttribute("href", "/transactions/2");
    expect(rowOf("Colruyt").getAllByRole("link", { name: "Crelan" })[0]).toHaveAttribute("href", "/transactions/1");
    const call = transactionsApi.listTransactions.mock.calls[0][0];
    expect(call.account).toBe("");
  });

  it("offers no add form, Import or account pills", async () => {
    transactionsApi.listTransactions.mockResolvedValue([]);
    renderAt("/transactions/all");
    await findTable();

    expect(screen.queryByText("Add transaction")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Import/ })).not.toBeInTheDocument();
    expect(screen.getByText("No transactions yet.")).toBeInTheDocument();
    expect(accountsApi.getAccount).not.toHaveBeenCalled();
  });

  it("says when nothing matches the filters", async () => {
    transactionsApi.listTransactions.mockResolvedValue([]);
    renderAt("/transactions/all?from=2026-12-01&to=2026-12-31");
    await findTable();
    expect(screen.getByText("No transactions match these filters.")).toBeInTheDocument();
  });

  it("shows an inline category change straight away", async () => {
    transactionsApi.updateTransaction.mockReturnValue(new Promise(() => {}));
    renderAt("/transactions/all");
    await findTable();

    rowOf("Delhaize").getAllByRole("button")[0].focus();
    await userEvent.keyboard("house{Enter}");

    expect(rowOf("Delhaize").getAllByRole("button")[0]).toHaveTextContent("Household");
    expect(transactionsApi.updateTransaction).toHaveBeenCalledWith(11, { category: 2 });
  });

  it("doesn't become the account Transactions reopens", async () => {
    window.localStorage.setItem("reconciled.lastAccount", "2");
    const { unmount } = renderAt("/transactions/all");
    await findTable();
    expect(window.localStorage.getItem("reconciled.lastAccount")).toBe("2");
    unmount();

    renderAt("/transactions");
    await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenLastCalledWith(expect.objectContaining({ account: 2 })));
  });
});

// See specs/transactions, "Including subcategories in the category filter"
// and "Opening a ledger on a date range".
describe("the category filter from the address", () => {
  const FOOD = [
    { id: 1, name: "Groceries", parent: null },
    { id: 5, name: "Food", parent: null },
    { id: 6, name: "Restaurants", parent: 5 },
  ];

  beforeEach(() => categoriesApi.listCategories.mockResolvedValue(FOOD));

  const lastCall = () => transactionsApi.listTransactions.mock.lastCall[0];

  it("opens on a parent with its subcategories and the dates", async () => {
    renderAt("/transactions/all?category=5&subcategories=1&from=2026-12-01&to=2026-12-31");
    await findTable();

    expect(screen.getByRole("button", { name: "Filter by category" })).toHaveTextContent("Food");
    expect(await screen.findByRole("checkbox", { name: "Include subcategories" })).toBeChecked();
    expect(screen.getByLabelText("From")).toHaveValue("2026-12-01");
    expect(screen.getByLabelText("To")).toHaveValue("2026-12-31");
    expect(lastCall()).toEqual(
      expect.objectContaining({ category: 5, with_subcategories: "1", date_from: "2026-12-01", date_to: "2026-12-31" }),
    );
  });

  it("lists the parent alone once Include subcategories is off", async () => {
    renderAt("/transactions/all?category=5&subcategories=1");
    await findTable();

    await userEvent.click(await screen.findByRole("checkbox", { name: "Include subcategories" }));
    await waitFor(() => expect(lastCall()).toEqual(expect.objectContaining({ category: 5, with_subcategories: "" })));
  });

  it("has no Include subcategories for a category without any", async () => {
    renderAt("/transactions/all?category=1");
    await findTable();
    await waitFor(() => expect(screen.getByRole("button", { name: "Filter by category" })).toHaveTextContent("Groceries"));
    expect(screen.queryByRole("checkbox", { name: "Include subcategories" })).not.toBeInTheDocument();
  });

  it("leaves an unknown category on All", async () => {
    renderAt("/transactions/all?category=99");
    await findTable();
    await waitFor(() => expect(lastCall()).toEqual(expect.objectContaining({ category: "" })));
  });

  it("turns Include subcategories on when a parent is picked, in an account's ledger too", async () => {
    renderAt("/transactions/1");
    await findTable();
    const filter = screen.getByRole("button", { name: "Filter by category" });
    filter.focus();
    await userEvent.keyboard("food{Enter}");

    expect(await screen.findByRole("checkbox", { name: "Include subcategories" })).toBeChecked();
    await waitFor(() =>
      expect(lastCall()).toEqual(expect.objectContaining({ account: 1, category: 5, with_subcategories: "1" })),
    );
  });
});
