import { act, render, screen, waitFor, within } from "@testing-library/react";
import { notifyDataChanged } from "../lib/dataChanged";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { TransactionsIndex, TransactionsPage } from "./TransactionsPage";
import { AccountsProvider } from "../accounts/AccountsContext";
import { ToastProvider } from "../components/ui/Toast";
import * as accountsApi from "../api/accounts";
import * as categoriesApi from "../api/categories";
import * as transactionsApi from "../api/transactions";
import { ReviewCountProvider } from "../review/ReviewCountContext";
import { linkedBankSync, resetBankSync, setBankSync } from "../test/bankSyncMock";

function Where() {
  const location = useLocation();
  return <p data-testid="where">{location.pathname + location.search}</p>;
}

// The ledger lives at /transactions/:accountId, inside the accounts context.
function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <AccountsProvider>
          <Routes>
            <Route path="/transactions" element={<TransactionsIndex />} />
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
  return {
    ...actual,
    listTransactions: vi.fn(),
    createTransaction: vi.fn(),
    updateTransaction: vi.fn(),
    deleteTransaction: vi.fn(),
    linkTransfer: vi.fn(),
    getReviewCount: vi.fn(),
  };
});

const ACCOUNTS = [{ id: 1, name: "Main Checking" }];
const CATEGORIES = [{ id: 1, name: "Groceries", parent: null }];
const TRANSACTIONS = [
  { id: 1, date: "2026-10-01", payee: "Store A", category: null, amount_cents: -1000 },
  { id: 2, date: "2026-10-02", payee: "Store B", category: null, amount_cents: -2000 },
];

function renderPage(path = "/transactions/1") {
  return renderAt(path);
}

// Generous timeout: under a full parallel test run the first render can
// take longer than findByRole's 1s default.
async function findTable() {
  return within(await screen.findByRole("table", {}, { timeout: 5000 }));
}

beforeEach(() => {
  vi.clearAllMocks();
  accountsApi.listAccounts.mockResolvedValue(ACCOUNTS);
  categoriesApi.listCategories.mockResolvedValue(CATEGORIES);
});

describe("TransactionsPage", () => {
  it("keeps existing rows visible through a background reload (no placeholder reappears)", async () => {
    let resolveSecondLoad;
    transactionsApi.listTransactions
      .mockResolvedValueOnce(TRANSACTIONS)
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveSecondLoad = resolve;
          }),
      );
    transactionsApi.updateTransaction.mockResolvedValue({});

    renderPage();
    const tbl = await findTable();
    expect(tbl.getByText("Store A")).toBeInTheDocument();

    await userEvent.click(tbl.getAllByRole("button", { name: "Edit" })[0]);
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByText("Store B")).toBeInTheDocument();
    expect(screen.queryByText("Loading...")).not.toBeInTheDocument();

    resolveSecondLoad(TRANSACTIONS);
    await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(2));
  });

  it("disables a row's Edit/Delete buttons immediately on Delete and removes the row once it resolves", async () => {
    transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
    let resolveDelete;
    transactionsApi.deleteTransaction.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveDelete = resolve;
        }),
    );

    renderPage();
    const tbl = await findTable();

    const [deleteStoreA] = tbl.getAllByRole("button", { name: "Delete" });
    const [editStoreA] = tbl.getAllByRole("button", { name: "Edit" });
    await userEvent.click(deleteStoreA);

    expect(deleteStoreA).toBeDisabled();
    expect(editStoreA).toBeDisabled();

    resolveDelete({});
    await waitFor(() => expect(within(screen.getByRole("table")).queryByText("Store A")).not.toBeInTheDocument());
    expect(within(screen.getByRole("table")).getByText("Store B")).toBeInTheDocument();
  });

  it("deleting calls the delete endpoint exactly once and does not trigger a list reload", async () => {
    transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
    transactionsApi.deleteTransaction.mockResolvedValue({});

    renderPage();
    const tbl = await findTable();
    await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1));

    await userEvent.click(tbl.getAllByRole("button", { name: "Delete" })[0]);

    await waitFor(() => expect(within(screen.getByRole("table")).queryByText("Store A")).not.toBeInTheDocument());
    expect(transactionsApi.deleteTransaction).toHaveBeenCalledTimes(1);
    expect(transactionsApi.deleteTransaction).toHaveBeenCalledWith(1);
    expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1);
  });

  it("picks the add form's category by typing and Tab", async () => {
    transactionsApi.listTransactions.mockResolvedValue([]);
    transactionsApi.createTransaction.mockResolvedValue({ id: 3 });
    renderPage();
    await userEvent.type(await screen.findByLabelText("Amount"), "-12.50");
    await userEvent.type(screen.getByLabelText("Payee"), "Corner shop");

    screen.getByRole("button", { name: "Category" }).focus();
    await userEvent.keyboard("groc{Tab}");
    expect(screen.getByLabelText("Notes")).toHaveFocus();
    expect(screen.getByRole("button", { name: "Category" })).toHaveTextContent("Groceries");

    await userEvent.click(screen.getByRole("button", { name: "Add transaction" }));
    await waitFor(() =>
      expect(transactionsApi.createTransaction).toHaveBeenCalledWith(expect.objectContaining({ category: 1 })),
    );
  });

  it("filters the ledger by typing a category, and clears it with All", async () => {
    transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
    renderPage();
    await findTable();
    const filter = screen.getByRole("button", { name: "Filter by category" });

    filter.focus();
    await userEvent.keyboard("groc{Enter}");
    await waitFor(() =>
      expect(transactionsApi.listTransactions).toHaveBeenLastCalledWith(expect.objectContaining({ category: 1 })),
    );

    filter.focus();
    await userEvent.keyboard("all{Enter}");
    await waitFor(() =>
      expect(transactionsApi.listTransactions).toHaveBeenLastCalledWith(expect.objectContaining({ category: "" })),
    );
  });

  describe("inline category changes", () => {
    function rowPicker(payee) {
      const row = within(screen.getByRole("table")).getByText(payee).closest("tr");
      return within(row).getAllByRole("button")[0];
    }

    function pending() {
      let resolve;
      let reject;
      const promise = new Promise((res, rej) => {
        resolve = res;
        reject = rej;
      });
      return { promise, resolve, reject };
    }

    it("shows the picked category before the save completes, without reloading", async () => {
      transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
      const update = pending();
      transactionsApi.updateTransaction.mockReturnValue(update.promise);
      renderPage();
      await findTable();
      await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1));

      rowPicker("Store A").focus();
      await userEvent.keyboard("groc{Enter}");

      expect(rowPicker("Store A")).toHaveTextContent("Groceries");
      expect(transactionsApi.updateTransaction).toHaveBeenCalledWith(1, { category: 1 });

      update.resolve({});
      await screen.findByText("Category updated.");
      expect(rowPicker("Store A")).toHaveTextContent("Groceries");
      expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1);
    });

    it("restores the previous category when the save fails", async () => {
      transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
      transactionsApi.updateTransaction.mockRejectedValue(new Error("Server said no"));
      renderPage();
      await findTable();

      rowPicker("Store A").focus();
      await userEvent.keyboard("groc{Enter}");

      await screen.findByText("Server said no");
      expect(rowPicker("Store A")).not.toHaveTextContent("Groceries");
    });

    it("shows a created category immediately and keeps it once saved", async () => {
      transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
      const create = pending();
      categoriesApi.createCategory.mockReturnValue(create.promise);
      transactionsApi.updateTransaction.mockResolvedValue({});
      renderPage();
      await findTable();
      await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1));

      rowPicker("Store A").focus();
      await userEvent.keyboard("Pets{Enter}");

      expect(rowPicker("Store A")).toHaveTextContent("Pets");
      expect(transactionsApi.updateTransaction).not.toHaveBeenCalled();

      create.resolve({ id: 9, name: "Pets", parent: null });
      await waitFor(() => expect(transactionsApi.updateTransaction).toHaveBeenCalledWith(1, { category: 9 }));
      await screen.findByText('Created "Pets" and assigned it.');
      expect(rowPicker("Store A")).toHaveTextContent("Pets");
      expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1);
    });

    it("drops the placeholder and restores the row when creating fails", async () => {
      transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
      categoriesApi.createCategory.mockRejectedValue(new Error("Name taken"));
      renderPage();
      await findTable();

      rowPicker("Store A").focus();
      await userEvent.keyboard("Pets{Enter}");

      await screen.findByText("Name taken");
      expect(rowPicker("Store A")).not.toHaveTextContent("Pets");
      expect(transactionsApi.updateTransaction).not.toHaveBeenCalled();
    });
  });

  describe("guessed categories", () => {
    const GUESSED = [
      {
        id: 1, date: "2026-10-01", payee: "Carrefour", category: 1, amount_cents: -1000,
        category_confirmed: false, category_source: "history",
      },
      {
        id: 2, date: "2026-10-02", payee: "Bakery", category: 1, amount_cents: -500,
        category_confirmed: true, category_source: "manual",
      },
    ];

    function rowPicker(payee) {
      const row = within(screen.getByRole("table")).getByText(payee).closest("tr");
      return within(row).getAllByRole("button")[0];
    }

    it("marks only unconfirmed rows, without changing the column width", async () => {
      transactionsApi.listTransactions.mockResolvedValue(GUESSED);
      renderPage();
      await findTable();

      expect(rowPicker("Carrefour")).toHaveAttribute("data-suggestion", "history");
      expect(rowPicker("Bakery")).not.toHaveAttribute("data-suggestion");
      for (const payee of ["Carrefour", "Bakery"]) {
        expect(rowPicker(payee)).toHaveClass("min-w-32");
        expect(rowPicker(payee).className).not.toMatch(/(^|\s)w-\d/);
      }
    });

    it("re-picking a guess with Enter confirms it at once, without a reload", async () => {
      transactionsApi.listTransactions.mockResolvedValue(GUESSED);
      transactionsApi.updateTransaction.mockResolvedValue({});
      renderPage();
      await findTable();
      await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1));

      rowPicker("Carrefour").focus();
      await userEvent.keyboard("{Enter}{Enter}");

      expect(rowPicker("Carrefour")).not.toHaveAttribute("data-suggestion");
      expect(transactionsApi.updateTransaction).toHaveBeenCalledWith(1, { category: 1 });
      await screen.findByText("Category updated.");
      expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1);
    });

    it("confirming a guess refreshes the nav's Review count", async () => {
      transactionsApi.listTransactions.mockResolvedValue(GUESSED);
      // Like the real API client, the save announces a change.
      transactionsApi.updateTransaction.mockImplementation(async () => {
        notifyDataChanged();
        return {};
      });
      transactionsApi.getReviewCount.mockResolvedValue({ count: 1 });
      render(
        <MemoryRouter initialEntries={["/transactions/1"]}>
          <ToastProvider>
            <ReviewCountProvider>
              <AccountsProvider>
                <Routes>
                  <Route path="/transactions/:accountId" element={<TransactionsPage />} />
                </Routes>
              </AccountsProvider>
            </ReviewCountProvider>
          </ToastProvider>
        </MemoryRouter>,
      );
      await findTable();
      await waitFor(() => expect(transactionsApi.getReviewCount).toHaveBeenCalledTimes(1));

      rowPicker("Carrefour").focus();
      await userEvent.keyboard("{Enter}{Enter}");

      await waitFor(() => expect(transactionsApi.getReviewCount).toHaveBeenCalledTimes(2));
    });

    it("a failed confirm turns the row back into a guess and shows the error", async () => {
      transactionsApi.listTransactions.mockResolvedValue(GUESSED);
      transactionsApi.updateTransaction.mockRejectedValue(new Error("Server said no"));
      renderPage();
      await findTable();

      rowPicker("Carrefour").focus();
      await userEvent.keyboard("{Enter}{Enter}");

      await screen.findByText("Server said no");
      expect(rowPicker("Carrefour")).toHaveAttribute("data-suggestion", "history");
      expect(rowPicker("Carrefour")).toHaveTextContent("Groceries");
    });
  });

  it("shows each transaction's notes in the ledger, with the full text as a tooltip", async () => {
    const long = "Birthday present for grandma, split with my sister - she pays me back next week";
    transactionsApi.listTransactions.mockResolvedValue([
      { ...TRANSACTIONS[0], notes: long },
      { ...TRANSACTIONS[1], notes: "" },
    ]);
    renderPage();
    const tbl = await findTable();

    expect(tbl.getByRole("columnheader", { name: "Notes" })).toBeInTheDocument();
    const cell = tbl.getByText(long);
    expect(cell).toHaveAttribute("title", long);
    // An empty note gets no tooltip.
    const storeB = tbl.getByText("Store B").closest("tr");
    expect(within(storeB).getAllByRole("cell")[2]).not.toHaveAttribute("title");
  });

  it("marks a row whose category is a tab, and doesn't offer the tab group", async () => {
    categoriesApi.listCategories.mockResolvedValue([
      ...CATEGORIES,
      { id: 10, name: "Tabs", parent: null, is_tab_group: true, is_tab: false },
      { id: 11, name: "Jan", parent: 10, is_tab_group: false, is_tab: true },
    ]);
    transactionsApi.listTransactions.mockResolvedValue([{ ...TRANSACTIONS[0], category: 11 }, TRANSACTIONS[1]]);
    renderPage();
    const tbl = await findTable();

    const row = tbl.getByText("Store A").closest("tr");
    const cell = within(row).getAllByRole("button")[0];
    expect(cell).toHaveTextContent("Tabs / Jan");
    expect(cell.querySelector("[data-testid='tab-icon']")).not.toBeNull();

    await userEvent.click(cell);
    expect(screen.queryByRole("option", { name: "Tabs" })).toBeNull();
    expect(screen.getByRole("option", { name: "Jan" })).toBeInTheDocument();
  });

  describe("transfers in the ledger", () => {
    const TWO_ACCOUNTS = [
      { id: 1, name: "Main Checking" },
      { id: 2, name: "Savings" },
    ];

    function rowPicker(payee) {
      const row = within(screen.getByRole("table")).getByText(payee).closest("tr");
      return within(row).getAllByRole("button")[0];
    }

    beforeEach(() => {
      accountsApi.listAccounts.mockResolvedValue(TWO_ACCOUNTS);
    });

    it("shows an existing transfer as → / ← the other account", async () => {
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], transfer: { counterpart_id: 9, account_id: 2, account_name: "Savings" } },
        {
          ...TRANSACTIONS[1],
          amount_cents: 2000,
          transfer: { counterpart_id: 8, account_id: 3, account_name: "Old savings" },
        },
      ]);
      renderPage();
      await findTable();

      expect(rowPicker("Store A")).toHaveTextContent("→ Savings");
      // An archived account isn't offered, but its name still shows.
      expect(rowPicker("Store B")).toHaveTextContent("← Old savings");
    });

    it("offers the other accounts only, not the current one", async () => {
      transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
      renderPage();
      await findTable();

      await userEvent.click(rowPicker("Store A"));

      expect(screen.getByText("→ Savings")).toBeInTheDocument();
      expect(screen.queryByText("→ Main Checking")).not.toBeInTheDocument();
    });

    it("marks a row as a transfer optimistically, without a reload", async () => {
      transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
      let resolveLink;
      transactionsApi.linkTransfer.mockReturnValue(new Promise((resolve) => (resolveLink = resolve)));
      renderPage();
      await findTable();
      await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1));

      rowPicker("Store A").focus();
      await userEvent.keyboard("sav{Enter}");

      expect(rowPicker("Store A")).toHaveTextContent("→ Savings");
      expect(transactionsApi.linkTransfer).toHaveBeenCalledWith(1, 2);

      resolveLink({
        transaction: { ...TRANSACTIONS[0], transfer: { counterpart_id: 9, account_id: 2, account_name: "Savings" } },
        counterpart: {},
      });
      await screen.findByText("Marked as a transfer with Savings.");
      expect(rowPicker("Store A")).toHaveTextContent("→ Savings");
      expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(1);
    });

    it("puts the row back when linking fails", async () => {
      transactionsApi.listTransactions.mockResolvedValue([{ ...TRANSACTIONS[0], category: 1 }]);
      transactionsApi.linkTransfer.mockRejectedValue(new Error("Nope"));
      renderPage();
      await findTable();

      rowPicker("Store A").focus();
      await userEvent.keyboard("sav{Enter}");

      await screen.findByText("Nope");
      expect(rowPicker("Store A")).toHaveTextContent("Groceries");
    });

    it("picking a category for a transfer clears it on the row", async () => {
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], transfer: { counterpart_id: 9, account_id: 2, account_name: "Savings" } },
      ]);
      transactionsApi.updateTransaction.mockResolvedValue({});
      renderPage();
      await findTable();

      rowPicker("Store A").focus();
      await userEvent.keyboard("groc{Enter}");

      expect(rowPicker("Store A")).toHaveTextContent("Groceries");
      expect(rowPicker("Store A")).not.toHaveTextContent("Savings");
      expect(transactionsApi.updateTransaction).toHaveBeenCalledWith(1, { category: 1 });
    });

    // An external transfer keeps its link with a category on its budget
    // side - see the account-transfers spec.
    const FUNDS = { counterpart_id: 9, account_id: 3, account_name: "Funds", external: true };

    it("the ledger shows both", async () => {
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], category: 1, transfer: { ...FUNDS, takes_category: true } },
      ]);
      renderPage();
      await findTable();

      expect(rowPicker("Store A")).toHaveTextContent("→ Funds · Groceries");
    });

    it("picking a category on an external transfer keeps it", async () => {
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], transfer: { ...FUNDS, takes_category: true } },
      ]);
      transactionsApi.updateTransaction.mockResolvedValue({});
      renderPage();
      await findTable();

      rowPicker("Store A").focus();
      await userEvent.keyboard("groc{Enter}");

      expect(rowPicker("Store A")).toHaveTextContent("→ Funds · Groceries");
      expect(transactionsApi.updateTransaction).toHaveBeenCalledWith(1, { category: 1 });
    });

    it("the investment side offers no categories", async () => {
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], transfer: { ...FUNDS, takes_category: false } },
      ]);
      renderPage();
      await findTable();

      await userEvent.click(rowPicker("Store A"));

      expect(screen.queryByRole("option", { name: "Groceries" })).not.toBeInTheDocument();
      expect(screen.getByRole("option", { name: "Uncategorized" })).toBeInTheDocument();
    });
  });

  describe("transfers in the transaction form", () => {
    beforeEach(() => {
      accountsApi.listAccounts.mockResolvedValue([
        { id: 1, name: "Main Checking" },
        { id: 2, name: "Savings" },
      ]);
    });

    it("adds a transaction and then links it as a transfer", async () => {
      transactionsApi.listTransactions.mockResolvedValue([]);
      transactionsApi.createTransaction.mockResolvedValue({ id: 30 });
      transactionsApi.linkTransfer.mockResolvedValue({ transaction: {}, counterpart: {} });
      renderPage();
      await userEvent.type(await screen.findByLabelText("Amount"), "-500");
      await userEvent.type(screen.getByLabelText("Payee"), "Monthly saving");

      screen.getByRole("button", { name: "Category" }).focus();
      await userEvent.keyboard("sav{Tab}");
      expect(screen.getByRole("button", { name: "Category" })).toHaveTextContent("→ Savings");
      await userEvent.click(screen.getByRole("button", { name: "Add transaction" }));

      await waitFor(() => expect(transactionsApi.linkTransfer).toHaveBeenCalledWith(30, 2));
      expect(transactionsApi.createTransaction).toHaveBeenCalledWith(
        expect.objectContaining({ account: 1, category: null, amount_cents: -50000 }),
      );
      expect(transactionsApi.createTransaction.mock.invocationCallOrder[0]).toBeLessThan(
        transactionsApi.linkTransfer.mock.invocationCallOrder[0],
      );
    });

    it("saving a transfer without changing its target leaves out category and doesn't re-link", async () => {
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], notes: "", transfer: { counterpart_id: 9, account_id: 2, account_name: "Savings" } },
      ]);
      transactionsApi.updateTransaction.mockResolvedValue({});
      renderPage();
      const tbl = await findTable();

      await userEvent.click(tbl.getByRole("button", { name: "Edit" }));
      await userEvent.type(screen.getAllByLabelText("Notes").at(-1), "x");
      await userEvent.click(screen.getByRole("button", { name: "Save" }));

      await waitFor(() => expect(transactionsApi.updateTransaction).toHaveBeenCalled());
      expect(transactionsApi.updateTransaction.mock.calls[0][1]).not.toHaveProperty("category");
      expect(transactionsApi.linkTransfer).not.toHaveBeenCalled();
    });

    it("changing the transfer target in the edit form re-links it", async () => {
      accountsApi.listAccounts.mockResolvedValue([
        { id: 1, name: "Main Checking" },
        { id: 2, name: "Savings" },
        { id: 3, name: "Cash" },
      ]);
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], notes: "", transfer: { counterpart_id: 9, account_id: 2, account_name: "Savings" } },
      ]);
      transactionsApi.updateTransaction.mockResolvedValue({});
      transactionsApi.linkTransfer.mockResolvedValue({ transaction: {}, counterpart: {} });
      renderPage();
      const tbl = await findTable();

      await userEvent.click(tbl.getByRole("button", { name: "Edit" }));
      screen.getAllByRole("button", { name: "Category" }).at(-1).focus();
      await userEvent.keyboard("cash{Tab}");
      await userEvent.click(screen.getByRole("button", { name: "Save" }));

      await waitFor(() => expect(transactionsApi.linkTransfer).toHaveBeenCalledWith(1, 3));
      expect(transactionsApi.updateTransaction.mock.calls[0][1]).not.toHaveProperty("category");
    });

    it("picking a category in the edit form sends it, which unlinks the transfer", async () => {
      transactionsApi.listTransactions.mockResolvedValue([
        { ...TRANSACTIONS[0], notes: "", transfer: { counterpart_id: 9, account_id: 2, account_name: "Savings" } },
      ]);
      transactionsApi.updateTransaction.mockResolvedValue({});
      renderPage();
      const tbl = await findTable();

      await userEvent.click(tbl.getByRole("button", { name: "Edit" }));
      const pickers = screen.getAllByRole("button", { name: "Category" });
      pickers.at(-1).focus();
      await userEvent.keyboard("groc{Tab}");
      await userEvent.click(screen.getByRole("button", { name: "Save" }));

      await waitFor(() =>
        expect(transactionsApi.updateTransaction).toHaveBeenCalledWith(1, expect.objectContaining({ category: 1 })),
      );
      expect(transactionsApi.linkTransfer).not.toHaveBeenCalled();
    });
  });
});

describe("ledger per account", () => {
  const REVOLUT = { id: 1, name: "Revolut", current_balance_cents: 214000, archived: false };
  const CRELAN = { id: 2, name: "Crelan", current_balance_cents: 134200, archived: false };

  beforeEach(() => {
    window.localStorage.clear();
    accountsApi.listAccounts.mockResolvedValue([REVOLUT, CRELAN]);
    transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
  });

  it("opens the account in the address and remembers it", async () => {
    renderPage("/transactions/2");
    await findTable();

    expect(transactionsApi.listTransactions).toHaveBeenCalledWith(expect.objectContaining({ account: 2 }));
    expect(window.localStorage.getItem("reconciled.lastAccount")).toBe("2");
    expect(screen.queryByRole("combobox", { name: "Account" })).toBeNull();
  });

  it("opens the last account from the plain address, else the first", async () => {
    window.localStorage.setItem("reconciled.lastAccount", "2");
    const { unmount } = renderPage("/transactions");
    await findTable();
    expect(transactionsApi.listTransactions).toHaveBeenCalledWith(expect.objectContaining({ account: 2 }));
    unmount();

    window.localStorage.clear();
    vi.clearAllMocks();
    accountsApi.listAccounts.mockResolvedValue([REVOLUT, CRELAN]);
    transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
    renderPage("/transactions");
    await findTable();
    expect(transactionsApi.listTransactions).toHaveBeenCalledWith(expect.objectContaining({ account: 1 }));
  });

  it("shows an archived account without the add form", async () => {
    accountsApi.getAccount.mockResolvedValue({ id: 9, name: "Old", current_balance_cents: 0, archived: true });
    renderPage("/transactions/9");
    await findTable();

    expect(screen.getByText("Archived")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Add transaction" })).toBeNull();
    expect(transactionsApi.listTransactions).toHaveBeenCalledWith(expect.objectContaining({ account: 9 }));
    expect(window.localStorage.getItem("reconciled.lastAccount")).toBeNull();
  });

  it("sends an unknown account back with a notice", async () => {
    accountsApi.getAccount.mockRejectedValue(Object.assign(new Error("Not found."), { status: 404 }));
    renderPage("/transactions/99");

    expect(await screen.findByText("That account wasn't found.")).toBeInTheDocument();
    await findTable();
    expect(transactionsApi.listTransactions).toHaveBeenLastCalledWith(expect.objectContaining({ account: 1 }));
  });

  it("switches account with the pills", async () => {
    renderPage("/transactions/1");
    await findTable();
    const pills = screen.getByRole("navigation", { name: "Accounts" });
    expect(within(pills).getByRole("link", { name: "Revolut" })).toHaveAttribute("aria-current", "page");

    await userEvent.click(within(pills).getByRole("link", { name: "Crelan" }));

    await waitFor(() =>
      expect(transactionsApi.listTransactions).toHaveBeenLastCalledWith(expect.objectContaining({ account: 2 })),
    );
    expect(within(pills).getByRole("link", { name: "Crelan" })).toHaveAttribute("aria-current", "page");
  });

  it("offers Import on an empty ledger", async () => {
    transactionsApi.listTransactions.mockResolvedValue([]);
    renderPage("/transactions/2");

    const link = await screen.findByRole("link", { name: "Import" });
    expect(link).toHaveAttribute("href", "/import?account=2");
  });
});

describe("Opening a ledger on a date range", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    accountsApi.listAccounts.mockResolvedValue([{ id: 1, name: "Joint", current_balance_cents: 0, archived: false }]);
    categoriesApi.listCategories.mockResolvedValue([]);
    transactionsApi.listTransactions.mockResolvedValue([]);
  });

  it("fills both date filters from the address", async () => {
    renderPage("/transactions/1?from=2026-09-01&to=2026-09-30");
    await waitFor(() =>
      expect(transactionsApi.listTransactions).toHaveBeenCalledWith(
        expect.objectContaining({ date_from: "2026-09-01", date_to: "2026-09-30" }),
      ),
    );
    expect(await screen.findByLabelText("From")).toHaveValue("2026-09-01");
    expect(screen.getByLabelText("To")).toHaveValue("2026-09-30");
  });

  it("leaves a malformed date empty", async () => {
    renderPage("/transactions/1?from=september&to=2026-09-30");
    expect(await screen.findByLabelText("From")).toHaveValue("");
    expect(screen.getByLabelText("To")).toHaveValue("2026-09-30");
  });
});

describe("TransactionsPage bank sync", () => {
  beforeEach(() => {
    resetBankSync();
    transactionsApi.getReviewCount.mockResolvedValue({ count: 0 });
  });

  it("shows no sync status without linked bank accounts", async () => {
    transactionsApi.listTransactions.mockResolvedValue(TRANSACTIONS);
    renderPage();
    await findTable();
    expect(screen.queryByRole("button", { name: /Bank sync/ })).not.toBeInTheDocument();
  });

  it("shows the sync status and reloads the ledger when a sync ends", async () => {
    let resolveSecondLoad;
    transactionsApi.listTransactions.mockResolvedValueOnce(TRANSACTIONS).mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveSecondLoad = resolve;
        }),
    );
    setBankSync(linkedBankSync());
    renderPage();
    await findTable();
    expect(screen.getByRole("button", { name: /Bank sync/ })).toBeInTheDocument();

    act(() => setBankSync(linkedBankSync(1)));
    await waitFor(() => expect(transactionsApi.listTransactions).toHaveBeenCalledTimes(2));
    expect(screen.getByText("Store B")).toBeInTheDocument();
    expect(screen.queryByText("Loading...")).not.toBeInTheDocument();
    await act(async () => resolveSecondLoad(TRANSACTIONS));
  });
});
