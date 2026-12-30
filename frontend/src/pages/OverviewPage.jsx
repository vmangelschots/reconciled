import {
  AlertTriangle,
  CalendarClock,
  ChartBarDecreasing,
  ChartPie,
  CheckCircle2,
  HandCoins,
  Inbox,
  Landmark,
  PiggyBank,
  RotateCcw,
  Tag,
  TrendingDown,
  Upload,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { getOverview } from "../api/overview";
import { getCategorySpending, getEverydayBalance, getNetWorth } from "../api/reports";
import { listTabs } from "../api/tabs";
import { CategorySpendingChart } from "../components/CategorySpendingChart";
import { CategorySpendingPie } from "../components/CategorySpendingPie";
import { EverydayMoneyChart } from "../components/EverydayMoneyChart";
import { NetWorthPanel } from "../components/NetWorthChart";
import { OpenTabsCard } from "../components/OpenTabsCard";
import { Amount } from "../components/ui/Amount";
import { Button, buttonVariants } from "../components/ui/Button";
import { EmptyState } from "../components/ui/EmptyState";
import { ListRow } from "../components/ui/ListRow";
import { MonthSwitcher } from "../components/ui/MonthSwitcher";
import { PageHeader } from "../components/ui/PageHeader";
import { BankSyncStatus } from "../components/BankSyncStatus";
import { useBankSync } from "../bankSync/BankSyncContext";
import { Panel } from "../components/ui/Panel";
import { PillSwitch } from "../components/ui/PillSwitch";
import { StatusBadge } from "../components/ui/StatusBadge";
import { Stat } from "../components/ui/Stat";
import { useMediaQuery } from "../hooks/useMediaQuery";
import { useReport } from "../hooks/useReport";
import { cn } from "../lib/cn";
import { formatShortDate } from "../lib/dates";
import { freshness, plural, staleImports } from "../lib/importFreshness";
import { billWarning } from "../lib/budgetOverview";
import { bufferWarnings, envelopeWarnings } from "../lib/envelopes";
import { formatMoney, formatMoneyWhole } from "../lib/money";
import { currentMonth, monthLabel, monthName } from "../lib/months";
import { formatDayMonth } from "../lib/yearlyBudgets";
import { VALUED_TYPES, tierLabel } from "../lib/tiers";
import { useAccounts } from "../accounts/AccountsContext";

// Which view "Spending by category" opens in, remembered per browser.
const CATEGORY_CHART_KEY = "reconciled-category-chart"; // "bars" | "pie"

function getStoredCategoryChart() {
  try {
    return window.localStorage.getItem(CATEGORY_CHART_KEY) === "pie" ? "pie" : "bars";
  } catch {
    return "bars";
  }
}

function storeCategoryChart(view) {
  try {
    window.localStorage.setItem(CATEGORY_CHART_KEY, view);
  } catch {
    // Private windows can refuse storage; the choice just isn't remembered.
  }
}

const whole = (cents) => formatMoneyWhole(cents);

// With accounts in more than one tier, the overview leads with Everyday.
const spansTiers = (data) => (data.tiers ?? []).length > 1;

function loadError(what) {
  return `Couldn't load ${what}.`;
}

// With accounts in more than one tier, the headline is the everyday money
// and the other tiers and net worth sit under it - see the overview spec's
// "Everyday money and net worth". Debt keeps the normal ink.
function BalanceTile({ data, month, isCurrent }) {
  const change = data.in_out.in_cents - data.in_out.out_cents;
  const when = isCurrent ? "this month" : `in ${monthName(month)}`;
  const others = (data.tiers ?? []).filter((t) => t.tier !== "everyday");
  const split = spansTiers(data);
  const worthChange = data.net_worth_change_cents;
  return (
    <div className="flex flex-col gap-3">
      <Stat
        label={split ? "Everyday" : "Balance"}
        note={isCurrent ? null : "Today"}
        value={whole(split ? data.everyday_cents : data.balance_cents)}
      >
        <span className={cn("text-sm", change > 0 ? "text-positive" : "text-ink-secondary")}>
          {formatMoneyWhole(change, { signed: true })} {when}
        </span>
      </Stat>
      {split && (
        <dl className="flex flex-col gap-1 border-t border-border pt-3 text-sm">
          {others.map((t) => (
            <div key={t.tier} className="flex items-baseline justify-between gap-4">
              <dt className="text-ink-secondary">{tierLabel(t.tier)}</dt>
              <dd className="num text-ink-primary">{whole(t.balance_cents)}</dd>
            </div>
          ))}
          <div className="flex items-baseline justify-between gap-4">
            <dt className="font-medium text-ink-primary">Net worth</dt>
            <dd className="num font-medium text-ink-primary">{whole(data.balance_cents)}</dd>
          </div>
          {worthChange != null && worthChange !== 0 && (
            <div className={cn("num text-right text-xs", worthChange > 0 ? "text-positive" : "text-ink-secondary")}>
              {formatMoneyWhole(worthChange, { signed: true })} {when}
            </div>
          )}
        </dl>
      )}
    </div>
  );
}

// The envelopes tile: the Budgets headline's figures - see specs/overview,
// "Envelopes tile". Before the start month, the month's spending.
function EnvelopesTile({ envelopes, month }) {
  if (!envelopes.started) {
    return (
      <Stat label="Spent" value={whole(envelopes.spent_cents)}>
        <Link to="/budgets" className="text-sm text-accent hover:underline">
          Start envelopes →
        </Link>
      </Stat>
    );
  }
  const toAssign = envelopes.to_assign_cents;
  return (
    <Stat
      label="To assign"
      tone={toAssign < 0 ? "critical" : "default"}
      value={
        <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <span data-testid="tile-to-assign">{whole(toAssign)}</span>
          {envelopes.shortfall_cents > 0 && (
            <StatusBadge tone="critical">{whole(envelopes.shortfall_cents)} short</StatusBadge>
          )}
        </span>
      }
    >
      <span className="sr-only">{`${whole(toAssign)} to assign`}</span>
      <span className="num text-sm text-ink-secondary">
        {whole(envelopes.filled_cents)} filled · {whole(envelopes.spent_cents)} spent
      </span>
      {envelopes.waiting_cents !== 0 && (
        <Link to="/review" className="text-sm text-ink-secondary hover:underline">
          {whole(envelopes.waiting_cents)} waiting for a category →
        </Link>
      )}
      <Link to={`/budgets?month=${month}`} className="text-sm text-accent hover:underline">
        Budgets →
      </Link>
    </Stat>
  );
}

// How fresh an account's data is: stale after STALE_IMPORT_DAYS, or when
// it was never imported. An account whose value is set by hand is never
// stale; it says when its value was last set instead.
function accountFreshness(account) {
  if (VALUED_TYPES.has(account.account_type)) {
    const text = account.last_value_date ? `value set ${formatDayMonth(account.last_value_date)}` : "No value set";
    return { text, stale: false, days: 0 };
  }
  return freshness(account.last_import_date, account.bank_linked);
}

function AccountsTile({ accounts }) {
  return (
    <ul className="-mx-5 -mb-2 flex flex-col">
      {accounts.map((a) => {
        const fresh = accountFreshness(a);
        return (
          <ListRow
            key={a.id}
            to={`/transactions/${a.id}`}
            primary={<span title={a.name}>{a.name}</span>}
            secondary={<span className={cn(fresh.stale && "text-warning")}>{fresh.text}</span>}
            end={<span className="num font-medium text-ink-primary">{whole(a.balance_cents)}</span>}
          />
        );
      })}
    </ul>
  );
}

// One line for every stale account, opening Import on the stalest. See the
// overview spec.
function staleImportItem(accounts) {
  const stale = staleImports(accounts);
  if (!stale) return null;
  return {
    key: "import",
    to: stale.stalest.bank_linked ? "/settings" : `/import?account=${stale.stalest.id}`,
    icon: <Upload className="h-4 w-4" />,
    primary: stale.text,
  };
}

// Buffer money lower at each of the last three month ends, after a lasting
// shortfall, opening Reports on the Liquidity view - see specs/overview,
// "Buffer money falling needs attention". Then the buffers making pots fill
// less this month, opening the buffer's sheet - "A buffer making pots fill
// less needs attention".
function pushBufferItems(items, attention, month) {
  const falling = attention.free_falling;
  if (falling) {
    items.push({
      key: "free-falling",
      to: "/reports?view=liquidity",
      icon: <TrendingDown className="h-4 w-4 text-ink-secondary" />,
      primary: `Buffer money down ${whole(falling.amount_cents)} in ${falling.months} months`,
      secondary: "See where it went in Liquidity",
    });
  }
  for (const b of bufferWarnings(attention)) {
    items.push({
      key: b.key,
      to: `/budgets?month=${month}&category=${b.id}`,
      icon: <PiggyBank className="h-4 w-4 text-ink-secondary" />,
      primary: b.primary,
      secondary: b.secondary,
    });
  }
}

function attentionItems(data, month, isCurrent) {
  const { attention, envelopes } = data;
  const items = [];
  if (attention.review_count > 0) {
    items.push({
      key: "review",
      to: "/review",
      icon: <Inbox className="h-4 w-4" />,
      primary: plural(attention.review_count, "guess to review", "guesses to review"),
    });
  }
  if (attention.uncategorized_count > 0) {
    const when = isCurrent ? "this month" : `in ${monthName(month)}`;
    items.push({
      key: "uncategorized",
      to: "/review",
      icon: <Tag className="h-4 w-4" />,
      primary:
        `${attention.uncategorized_count} uncategorized` +
        (envelopes.uncategorized_cents > 0 ? ` (${whole(envelopes.uncategorized_cents)} ${when})` : ""),
    });
  }
  for (const w of envelopeWarnings(attention, { buffers: false })) {
    items.push({
      key: w.key,
      to: `/budgets?month=${w.kind === "shortfall" ? currentMonth() : month}`,
      icon: w.upcoming ? (
        <CalendarClock className="h-4 w-4 text-ink-muted" />
      ) : (
        <AlertTriangle className="h-4 w-4 text-critical" />
      ),
      primary: w.primary,
      secondary: w.secondary,
      tone: w.critical ? "text-critical" : undefined,
    });
    if (w.kind === "shortfall") pushBufferItems(items, attention, month);
  }
  if (!attention.shortfall) pushBufferItems(items, attention, month);
  for (const b of attention.bills ?? []) items.push(billItem(b, month));
  for (const loan of attention.missed_loans ?? []) items.push(missedLoanItem(loan));
  if (attention.bank_sync_stopped) items.push(syncStoppedItem());
  for (const bank of attention.reconnect ?? []) items.push(reconnectItem(bank));
  const stale = staleImportItem(data.accounts);
  if (stale) items.push(stale);
  return items;
}

// A bank consent that ended or ends soon - see specs/overview, "Bank
// reconnect reminder". days_left is null for a link restored from a backup.
function reconnectText(bank) {
  if (bank.days_left === null) return `Reconnect ${bank.bank_name}`;
  if (bank.ended) {
    const days = -bank.days_left;
    return `Reconnect ${bank.bank_name}: sync stopped ${days <= 0 ? "today" : `${plural(days, "day", "days")} ago`}`;
  }
  return `Reconnect ${bank.bank_name}: ${plural(bank.days_left, "day", "days")} left`;
}

function syncStoppedItem() {
  return {
    key: "bank-sync-stopped",
    to: "/settings",
    icon: <Landmark className="h-4 w-4 text-warning" />,
    primary: "Bank sync stopped: check your Enable Banking key",
  };
}

function reconnectItem(bank) {
  return {
    key: `reconnect-${bank.bank_name}`,
    to: "/settings",
    icon: <Landmark className="h-4 w-4 text-warning" />,
    primary: reconnectText(bank),
  };
}

// A loan installment whose payment wasn't seen - see specs/overview,
// "Missed loan payments". The second line tells two loans paid from one
// account apart.
function missedLoanItem(loan) {
  return {
    key: `loan-${loan.account_id}`,
    to: `/transactions/${loan.account_id}/schedule?installment=${loan.installment}`,
    icon: <AlertTriangle className="h-4 w-4 text-critical" />,
    primary: `${loan.name}: payment of ${formatDayMonth(loan.date)} not seen`,
    secondary: `Installment ${loan.installment} of ${loan.term_months} · ${formatMoney(loan.payment_cents)} from ${loan.paid_from_name}`,
    tone: "text-critical",
  };
}

// A missed bill - see specs/bill-budgets.
function billItem(b, month) {
  const { primary, secondary } = billWarning(b);
  return {
    key: `bill-${b.bill_id}`,
    to: `/budgets?month=${month}`,
    icon: <AlertTriangle className="h-4 w-4 text-critical" />,
    primary,
    secondary,
    tone: "text-critical",
  };
}


function NeedsAttention({ data, month, isCurrent }) {
  const items = attentionItems(data, month, isCurrent);
  if (items.length === 0) {
    return (
      <EmptyState compact className="px-5 pb-4" icon={<CheckCircle2 className="h-4 w-4 text-positive" />}>
        Everything is in order.
      </EmptyState>
    );
  }
  return (
    <ul className="flex flex-col pb-2">
      {items.map(({ key, ...item }) => (
        <ListRow key={key} {...item} />
      ))}
    </ul>
  );
}

function recentLabel(row) {
  if (row.transfer_account_name) return "Transfer";
  if (row.part_count > 0) return `Split · ${row.part_count}`;
  return row.category_label ?? "Uncategorized";
}

// A transfer between the user's accounts reads "<from> → <to>" with the
// amount moved; otherwise the payee and its signed amount. With several
// accounts, the account name sits under the amount; a covered entry
// always shows "Paid by <tab>" there.
function RecentTransactions({ rows, showAccounts }) {
  if (rows.length === 0) {
    return <EmptyState className="pb-4">No transactions yet.</EmptyState>;
  }
  return (
    <ul className="flex flex-col pb-2">
      {rows.map((row) => (
        <ListRow
          key={row.id}
          // A covered entry - what a tab's person paid for the user -
          // opens its tab, where it's edited.
          to={row.paid_by_tab != null ? `/tabs/${row.paid_by_tab}` : undefined}
          icon={row.is_tab ? <HandCoins className="h-4 w-4" /> : null}
          primary={
            row.transfer_account_name
              ? row.amount_cents < 0
                ? `${row.account_name} → ${row.transfer_account_name}`
                : `${row.transfer_account_name} → ${row.account_name}`
              : row.payee
          }
          secondary={`${formatShortDate(row.date)} · ${recentLabel(row)}`}
          end={
            <span className="flex flex-col items-end">
              {row.transfer_account_name ? (
                <Amount cents={Math.abs(row.amount_cents)} />
              ) : (
                <Amount cents={row.amount_cents} signed />
              )}
              {(showAccounts || row.paid_by_tab != null) && !row.transfer_account_name && (
                <span className="max-w-28 truncate text-xs text-ink-muted">{row.account_name}</span>
              )}
            </span>
          }
        />
      ))}
    </ul>
  );
}

function TableToggle({ shown, onToggle, short = false }) {
  return (
    <Button type="button" variant="ghost" size="sm" onClick={onToggle} aria-pressed={short ? shown : undefined}>
      {short ? "Table" : shown ? "Hide table" : "Show as table"}
    </Button>
  );
}

const CATEGORY_VIEWS = [
  { value: "bars", label: "Bars", Icon: ChartBarDecreasing },
  { value: "pie", label: "Pie", Icon: ChartPie },
];

// A household with nothing in it yet - see specs/overview, "First run".
function FirstRun() {
  return (
    <Panel flush>
      <EmptyState
        className="px-5 pt-2"
        icon={<Landmark className="h-6 w-6" />}
        action={
          <Link to="/accounts" className={buttonVariants()}>
            Add your accounts
          </Link>
        }
      >
        <span className="block text-base font-medium text-ink-primary">Welcome. Let's set up your budget.</span>
        Add your accounts first, then bring in your transactions.
      </EmptyState>
      <ul className="divide-y divide-border border-t border-border">
        <ListRow
          to="/settings#bank-connections"
          icon={<Landmark className="h-4 w-4" />}
          primary="Connect your bank"
          secondary="New transactions arrive by themselves"
        />
        <ListRow
          to="/import"
          icon={<Upload className="h-4 w-4" />}
          primary="Import a file"
          secondary="Upload an export from your bank"
        />
        <ListRow
          to="/settings#backup"
          icon={<RotateCcw className="h-4 w-4" />}
          primary="Restore a backup"
          secondary="Start from a file you already have"
        />
      </ul>
    </Panel>
  );
}

/**
 * The home page: how all accounts together are doing in one month, and
 * what needs attention. Each panel loads and fails on its own. See specs/overview.
 */
export function OverviewPage() {
  const thisMonth = currentMonth();
  const [month, setMonth] = useState(thisMonth);
  const isCurrent = month === thisMonth;
  const isWide = useMediaQuery("(min-width: 640px)");
  const isLarge = useMediaQuery("(min-width: 1024px)");
  const { accounts, loaded } = useAccounts();
  const [categoryTable, setCategoryTable] = useState(false);
  const [categoryView, setCategoryView] = useState(getStoredCategoryChart);
  const [everydayTable, setEverydayTable] = useState(false);

  // Every panel reloads when a bank sync ends.
  const { version } = useBankSync();
  const key = `${month}#${version}`;
  const overview = useReport(() => getOverview(month), loaded && accounts.length > 0 ? key : null);
  const spending = useReport(() => getCategorySpending(month), key);
  const everyday = useReport(() => getEverydayBalance(month), key);
  const netWorth = useReport(getNetWorth, `net-worth#${version}`);
  const tabs = useReport(listTabs, `tabs#${version}`);

  const header = (
    <PageHeader
      title="Overview"
      actions={
        <>
          <BankSyncStatus />
          <Link to="/import" className={buttonVariants({ variant: "outline" })}>
            <Upload className="h-4 w-4" aria-hidden="true" />
            Import
          </Link>
        </>
      }
    >
      <MonthSwitcher month={month} onChange={setMonth} short={!isWide} />
    </PageHeader>
  );

  if ((loaded && accounts.length === 0) || overview.data?.has_transactions === false) {
    return (
      <section className="flex flex-col gap-6">
        {header}
        <FirstRun />
      </section>
    );
  }

  const data = overview.data;
  const overviewError = overview.error ? loadError("the overview") : null;
  const tileLoading = !data && !overviewError;
  const hasTabs = tabs.data && tabs.data.length > 0;
  const netWorthPanel = (
    <NetWorthPanel
      months={netWorth.data?.months}
      projection={netWorth.data?.projection}
      loading={netWorth.loading && !netWorth.data}
      error={netWorth.error ? loadError("net worth") : null}
      selectedMonth={month}
      sideColumn={isLarge}
    />
  );

  return (
    <section className="flex flex-col gap-6">
      {header}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Panel aria-label="Balance summary" loading={tileLoading} error={overviewError}>
          {data && <BalanceTile data={data} month={month} isCurrent={isCurrent} />}
        </Panel>
        <Panel aria-label="Envelopes" loading={tileLoading} error={overviewError}>
          {data && <EnvelopesTile envelopes={data.envelopes} month={month} />}
        </Panel>
        <Panel aria-label="Accounts" loading={tileLoading} error={overviewError}>
          {data && (
            <div className="flex flex-col gap-1">
              <span className="text-xs font-medium tracking-wide text-ink-muted uppercase">Accounts</span>
              <AccountsTile accounts={data.accounts} />
            </div>
          )}
        </Panel>
      </div>

      {/* DOM order is the phone order; on wide screens the side column
          (attention, tabs) moves to the right of the main one. */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3 lg:items-start">
        <div className="flex flex-col gap-4 lg:col-start-3 lg:row-start-1">
          <Panel title="Needs attention" flush loading={tileLoading} error={overviewError}>
            {data && <NeedsAttention data={data} month={month} isCurrent={isCurrent} />}
          </Panel>
          {hasTabs && (
            <Panel title="Open tabs" flush>
              <OpenTabsCard tabs={tabs.data} compact />
            </Panel>
          )}
          {isLarge && netWorthPanel}
        </div>
        <div className="flex flex-col gap-4 lg:col-span-2 lg:col-start-1 lg:row-start-1">
          <Panel
            title={data && !spansTiers(data) ? "Balance" : "Everyday"}
            loading={everyday.loading && !everyday.data}
            error={everyday.error ? loadError("the everyday balance") : null}
            actions={
              everyday.data && (
                <TableToggle shown={everydayTable} onToggle={() => setEverydayTable((v) => !v)} short={!isWide} />
              )
            }
          >
            {everyday.data && (
              <EverydayMoneyChart
                data={everyday.data}
                accounts={data?.accounts}
                showTable={everydayTable}
              />
            )}
          </Panel>
          <Panel
            title="Spending by category"
            loading={spending.loading && !spending.data}
            error={spending.error ? loadError("spending per category") : null}
            actions={
              spending.data && (
                <>
                  <PillSwitch
                    label="Chart view"
                    options={CATEGORY_VIEWS}
                    value={categoryView}
                    onChange={(view) => {
                      setCategoryView(view);
                      storeCategoryChart(view);
                    }}
                  />
                  <TableToggle shown={categoryTable} onToggle={() => setCategoryTable((v) => !v)} short={!isWide} />
                </>
              )
            }
          >
            {spending.data &&
              (categoryView === "pie" ? (
                <CategorySpendingPie
                  key={spending.data.month}
                  data={spending.data}
                  monthLabel={monthLabel(spending.data.month)}
                  showTable={categoryTable}
                />
              ) : (
                <CategorySpendingChart
                  key={spending.data.month}
                  data={spending.data}
                  monthLabel={monthLabel(spending.data.month)}
                  showTable={categoryTable}
                />
              ))}
          </Panel>
          <Panel
            title="Recent transactions"
            flush
            loading={tileLoading}
            error={overviewError}
            actions={
              <Link to="/transactions" className="text-accent hover:underline">
                View all →
              </Link>
            }
          >
            {data && <RecentTransactions rows={data.recent} showAccounts={data.accounts.length > 1} />}
          </Panel>
          {!isLarge && netWorthPanel}
        </div>
      </div>
    </section>
  );
}
