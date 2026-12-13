import { AlertTriangle, CalendarClock, Check, ChevronDown, ChevronRight, Landmark, Plus, TrendingDown, TrendingUp } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { addBillFromPayment, combineCategory, getSplitPreview, setCategoryBills, splitCategory } from "../api/categories";
import { useSpendingCell } from "../hooks/useSpendingCell";
import { BILL_TONE, billLabel, reviewItems } from "../lib/budgetOverview";
import { MONTHLY_KINDS, conditionWord, money, ruleCaption } from "../lib/envelopes";
import { formatDayMonth } from "../lib/yearlyBudgets";
import { formatMoney } from "../lib/money";
import { currentMonth, monthLabel, monthName } from "../lib/months";
import { BudgetEditor, RemoveRule } from "./BudgetEditor";
import { SpendingRows } from "./SpendingRows";
import { PotSettings } from "./envelopes/PotSettings";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "./ui/Dialog";
import { BillBar } from "./BillBar";
import { ProgressBar } from "./ui/ProgressBar";
import { Stat } from "./ui/Stat";
import { Sheet } from "./ui/Sheet";
import { Button } from "./ui/Button";
import { Input } from "./ui/Input";
import { StatusBadge } from "./ui/StatusBadge";
import { useToast } from "./ui/Toast";

const CHIP_ICON = {
  paid: <Check className="h-3 w-3" aria-hidden="true" />,
  paid_over: <TrendingUp className="h-3 w-3" aria-hidden="true" />,
  paid_under: <TrendingDown className="h-3 w-3" aria-hidden="true" />,
  due_soon: <CalendarClock className="h-3 w-3" aria-hidden="true" />,
  missed: <AlertTriangle className="h-3 w-3" aria-hidden="true" />,
};

// The month's bills, each with its state - see specs/bill-budgets.
function BillList({ bills, through, fromPayments = false }) {
  if (bills.length === 0) {
    return (
      <p className="px-5 pb-3 text-sm text-ink-muted">
        No bills yet. Add one with Edit bills{fromPayments ? ", or from a payment above" : ""}.
      </p>
    );
  }
  return (
    <ul className="flex flex-col pb-2" aria-label="This month's bills">
      {bills.map((bill) => {
        const label = billLabel(bill, through);
        const tone = BILL_TONE[bill.state];
        return (
          <li key={bill.id} className="flex items-center gap-3 px-5 py-1.5">
            <span className="num w-6 shrink-0 text-right text-sm text-ink-muted">{bill.day}</span>
            {bill.source === "loan" ? (
              <Link
                to={`/transactions/${bill.loan_account_id}/schedule`}
                className="flex min-w-0 flex-1 items-center gap-1.5 text-sm font-medium text-ink-primary hover:underline"
              >
                <span className="truncate">{bill.name}</span>
                <Landmark className="h-3.5 w-3.5 shrink-0 text-ink-muted" aria-label="From a loan" />
              </Link>
            ) : (
              <span className="min-w-0 flex-1 truncate text-sm font-medium text-ink-primary">{bill.name}</span>
            )}
            <span className="num text-sm text-ink-primary">{formatMoney(bill.amount_cents)}</span>
            <span className="flex min-w-20 shrink-0 justify-end">
              {label && (
                <StatusBadge
                  tone={tone === "reminder" || bill.state === "paid_over" || bill.state === "paid_under" ? "neutral" : tone}
                  icon={CHIP_ICON[bill.state]}
                >
                  {label}
                </StatusBadge>
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

// One "Not a bill" payment, with Add as bill opening a name field in place.
function ExtraItem({ payment, onAdd }) {
  const [naming, setNaming] = useState(false);
  const [name, setName] = useState(payment.payee);
  const [saving, setSaving] = useState(false);

  async function add(event) {
    event.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    try {
      await onAdd(payment, name.trim());
    } finally {
      setSaving(false);
    }
  }

  const facts = `${formatDayMonth(payment.date)} · ${payment.payee} · ${formatMoney(payment.amount_cents)}`;
  if (naming) {
    return (
      <li>
        <form onSubmit={add} className="flex flex-wrap items-center gap-2 px-3 py-2" aria-label={`Add ${payment.payee} as a bill`}>
          <Input
            value={name}
            onChange={(e) => setName(e.target.value)}
            onFocus={(e) => e.target.select()}
            autoFocus
            aria-label="Bill name"
            className="h-8 min-w-0 flex-1"
          />
          <span className="num text-xs text-ink-muted">
            day {Number(payment.date.slice(8, 10))} · {formatMoney(payment.amount_cents)}
          </span>
          <span className="ml-auto flex gap-2">
            <Button type="button" size="sm" variant="ghost" className="h-7" onClick={() => setNaming(false)}>
              Cancel
            </Button>
            <Button type="submit" size="sm" className="h-7" disabled={saving}>
              Add
            </Button>
          </span>
        </form>
      </li>
    );
  }
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2">
      <span className="num min-w-0 flex-1 text-xs text-ink-secondary">{facts}</span>
      <Button type="button" size="sm" variant="ghost" className="h-7 px-2 text-accent" onClick={() => setNaming(true)}>
        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
        Add as bill
      </Button>
    </li>
  );
}

// What to look at in this month or the last one: bills paid at another
// amount, and payments that pay no bill - see specs/bill-budgets.
function ToReview({ items, onUpdate, onAdd }) {
  return (
    <section className="border-b border-border px-5 py-3" aria-label="To review">
      <h3 className="pb-1.5 text-xs font-medium tracking-wide text-ink-muted uppercase">To review</h3>
      <ul className="flex flex-col divide-y divide-border rounded-lg bg-surface-2">
        {items.map((item) =>
          item.kind === "price" ? (
            <li key={item.key} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2">
              <span className="min-w-0 flex-1 text-xs text-ink-secondary">{item.text}</span>
              <Button type="button" size="sm" variant="outline" className="h-7" onClick={() => onUpdate(item.bill)}>
                Update
              </Button>
            </li>
          ) : (
            <ExtraItem key={item.key} payment={item.payment} onAdd={onAdd} />
          ),
        )}
      </ul>
    </section>
  );
}

// A Bills category's sheet: what to review, its bills once (Edit bills turns
// them into the editor), and its transactions folded away - see
// specs/budget-overview and specs/bill-budgets.
function BillsBody({ row, category, month, startMonth, spending, categories, onSaved, onChanged }) {
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [showTransactions, setShowTransactions] = useState(false);
  const isLoan = category.loans?.length > 0;
  const manual = row.billLines.filter((b) => b.source !== "loan");
  const count = spending.cell.data?.rows.length;

  async function refresh(message) {
    toast.success(message);
    await onChanged();
  }

  async function update(bill) {
    try {
      await setCategoryBills(
        category.id,
        manual.map((b) => ({
          id: b.id,
          name: b.name,
          day: b.day,
          amount_cents: b.id === bill.id ? bill.paid_cents : b.amount_cents,
        })),
        month,
      );
      await refresh(`${bill.name} is ${formatMoney(bill.paid_cents)} from ${monthLabel(month)} on.`);
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    }
  }

  async function add(payment, name) {
    try {
      await addBillFromPayment(category.id, payment.id, name);
      await refresh(`Added ${name} as a bill.`);
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    }
  }

  return (
    <>
      {!isLoan && row.review.length > 0 && <ToReview items={row.review} onUpdate={update} onAdd={add} />}
      <section className="border-b border-border" aria-label="Bills">
        <div className="flex items-center justify-between px-5 pt-3 pb-1">
          <h3 className="text-xs font-medium tracking-wide text-ink-muted uppercase">Bills</h3>
          {!isLoan && !editing && (
            <span className="flex items-center gap-1">
              <RemoveRule category={category} onSaved={onSaved} className="h-7 px-2" />
              <Button type="button" size="sm" variant="ghost" className="h-7 px-2 text-accent" onClick={() => setEditing(true)}>
                Edit bills
              </Button>
            </span>
          )}
        </div>
        {editing ? (
          <div className="px-5 pt-1 pb-4">
            <BudgetEditor
              key={`${row.id}/${manual.map((b) => `${b.id}:${b.amount_cents}`).join(",")}`}
              category={category}
              month={month}
              startMonth={startMonth}
              bills={manual}
              onSaved={onSaved}
              onCancel={() => setEditing(false)}
            />
          </div>
        ) : (
          <>
            <BillList bills={row.billLines} through={row.through} fromPayments={!isLoan && row.review.length > 0} />
            {isLoan && (
              <div className="px-5 pb-4">
                <BudgetEditor category={category} month={month} startMonth={startMonth} />
              </div>
            )}
          </>
        )}
      </section>
      <button
        type="button"
        onClick={() => setShowTransactions((v) => !v)}
        aria-expanded={showTransactions}
        className="flex w-full items-center justify-between px-5 py-3 text-left text-sm text-ink-secondary hover:bg-surface-2"
      >
        <span>{count == null ? `Transactions in ${monthLabel(month)}` : `${count} transactions in ${monthLabel(month)}`}</span>
        {showTransactions ? (
          <ChevronDown className="h-4 w-4" aria-hidden="true" />
        ) : (
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        )}
      </button>
      {showTransactions && <SpendingRows spending={spending} categories={categories} emptyText="No transactions this month." />}
    </>
  );
}

// The month's figures for a pot: Filled, Spent and Available, the
// proposal, and what its rule adds (the year's amount filled, what a By
// date or Save up to pot holds).
function PotFigures({ pot, month, onAutofill }) {
  const rule = pot.rule;
  const toFill = pot.proposal_cents != null ? pot.proposal_cents - pot.filled_cents : null;
  const year = month.slice(0, 4);
  let extra = null;
  if (pot.kind === "yearly" && rule.amount_cents != null) {
    extra = {
      text: `Filled ${money(pot.filled_this_year_cents ?? 0)} of ${money(rule.amount_cents)} in ${year}`,
      bar: { value: pot.filled_this_year_cents ?? 0, max: rule.amount_cents },
    };
  } else if (pot.kind === "target" && rule.amount_cents != null) {
    extra = {
      text: `Holds ${money(Math.max(0, pot.available_cents))} of ${money(rule.amount_cents)} · ${ruleCaption(pot).split(" by ")[1] ? `due ${ruleCaption(pot).split(" by ")[1]}` : ""}`,
      bar: { value: Math.max(0, pot.available_cents), max: rule.amount_cents, tone: "positive" },
    };
  } else if (pot.kind === "save_up" && rule.cap_cents) {
    extra = {
      text: `Holds ${money(Math.max(0, pot.available_cents))} of ${money(rule.cap_cents)} max`,
      bar: { value: Math.max(0, pot.available_cents), max: rule.cap_cents, tone: "positive" },
    };
  }
  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-3 gap-2">
        <Stat size="sm" label="Filled" value={money(pot.filled_cents)} />
        <Stat size="sm" label="Spent" value={money(pot.spent_cents)} />
        <Stat size="sm" label="Available" value={money(pot.available_cents)} tone={pot.available_cents < 0 ? "critical" : "default"} />
      </div>
      {extra && (
        <div className="flex flex-col gap-1">
          <span className="text-xs text-ink-secondary">{extra.text}</span>
          <ProgressBar label={extra.text} {...extra.bar} />
        </div>
      )}
      {pot.kind === "manual" && !(toFill > 0) ? null : toFill == null ? null : toFill > 0 ? (
        <p className="flex items-center gap-2 text-xs text-ink-secondary">
          {money(toFill)} still to fill for {monthName(month)}
          <Button size="sm" variant="outline" className="h-7" onClick={onAutofill}>
            Autofill
          </Button>
        </p>
      ) : (
        <p className="flex items-center gap-1 text-xs text-ink-muted">
          Proposal for {monthName(month)}: {money(pot.proposal_cents)}
          {pot.rule?.condition?.holds && MONTHLY_KINDS.has(pot.kind) && ` (${conditionWord(pot.rule.condition.percent)})`}
          <Check className="h-3.5 w-3.5 text-positive" aria-hidden="true" />
        </p>
      )}
    </div>
  );
}

// The day a month's bill states are given as of: today in the current
// month, else the month's last day.
function throughFor(month) {
  if (month === currentMonth()) {
    const now = new Date();
    return `${month}-${String(now.getDate()).padStart(2, "0")}`;
  }
  const [y, m] = month.split("-").map(Number);
  return `${month}-${String(new Date(y, m, 0).getDate()).padStart(2, "0")}`;
}

function SheetBody({ entry, category, month, startMonth, categories, onAutofill, onSaved, onClose, onChanged, onOpen }) {
  const spending = useSpendingCell({ category: entry.id, month }, onChanged);
  const pot = entry.pot;
  // Turning on Buffer for a pot without a maximum switches the rule editor
  // to Save up to; saving it marks the pot.
  const [asBuffer, setAsBuffer] = useState(false);
  const buffers = categories.filter((c) => c.is_reserve && c.id !== entry.id);

  if (pot?.kind === "bills") {
    const row = {
      id: pot.category_id,
      billLines: pot.bills ?? [],
      through: throughFor(month),
      review: reviewItems({ ...pot, bills: pot.bills ?? [] }),
    };
    return (
      <div className="min-h-0 flex-1 overflow-y-auto">
        <SheetHeader entry={entry} month={month} onAutofill={onAutofill} />
        <BillsBody
          row={row}
          category={category}
          month={month}
          startMonth={startMonth}
          spending={spending}
          categories={categories}
          onSaved={onSaved}
          onChanged={onChanged}
        />
        <PotSettings category={category} isPot onSaved={onSaved} />
        <CategoriesLink />
      </div>
    );
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <SheetHeader entry={entry} month={month} onAutofill={onAutofill} />
      <div className="border-b border-border px-5 py-4">
        {entry.coveredBy ? (
          <p className="text-sm text-ink-secondary">
            {entry.coveredBy.name} holds the pot. Split {entry.coveredBy.name} into subcategory pots to give{" "}
            {entry.name} its own.{" "}
            <button type="button" className="text-accent hover:underline" onClick={() => onOpen(entry.coveredBy.id)}>
              Open {entry.coveredBy.name}
            </button>
          </p>
        ) : (
          <BudgetEditor
            key={`${entry.id}${asBuffer ? "/buffer" : ""}`}
            category={category}
            month={month}
            amountCents={pot?.rule?.amount_cents ?? null}
            capCents={pot?.rule?.cap_cents ?? null}
            ownMonth={pot?.rule?.own_month}
            startMonth={startMonth}
            buffers={buffers}
            markBuffer={asBuffer}
            onSaved={(...args) => {
              setAsBuffer(false);
              onSaved(...args);
            }}
            onCancel={asBuffer ? () => setAsBuffer(false) : onClose}
          />
        )}
        {category && <CoverActions category={category} categories={categories} onSaved={onSaved} />}
      </div>
      {!entry.income && (
        <PotSettings
          category={category}
          isPot={pot != null}
          onSaved={onSaved}
          bufferPending={asBuffer}
          onBufferPending={setAsBuffer}
        />
      )}
      <h3 className="px-5 pt-4 text-xs font-medium tracking-wide text-ink-muted uppercase">
        Transactions in {monthLabel(month)}
      </h3>
      <SpendingRows spending={spending} categories={categories} emptyText="No transactions this month." />
      <CategoriesLink />
    </div>
  );
}

/**
 * A parent's "Make one pot for <Parent>" or "Split into subcategory pots" -
 * see openspec/specs/envelopes, "Make one pot or split it". Splitting first
 * shows each pot's balance after it.
 */
function CoverActions({ category, categories, onSaved }) {
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const subs = categories.filter((c) => c.parent === category.id);
  if (category.parent != null || subs.length === 0 || category.budget_kind === "income") return null;
  const covers = category.covers_subcategories;
  const ruleKinds = new Set(["manual", "income"]);
  const hasRule = !ruleKinds.has(category.budget_kind);
  const subRules = subs.filter((c) => !ruleKinds.has(c.budget_kind));
  // A parent with a rule covers; one whose subcategories have rules can't.
  if (covers && hasRule) return null;
  if (!covers && subRules.length > 0) return null;

  async function run(fn, message) {
    setBusy(true);
    try {
      await fn();
      onSaved(category.id, true, message);
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    } finally {
      setBusy(false);
      setPreview(null);
    }
  }

  async function askSplit() {
    try {
      setPreview((await getSplitPreview(category.id)).pots);
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    }
  }

  return (
    <div className="mt-3 border-t border-border pt-3">
      {covers ? (
        <Button type="button" size="sm" variant="ghost" className="text-accent" disabled={busy} onClick={askSplit}>
          Split into subcategory pots
        </Button>
      ) : (
        <Button
          type="button"
          size="sm"
          variant="ghost"
          className="text-accent"
          disabled={busy}
          onClick={() => run(() => combineCategory(category.id), `${category.name} is one pot now.`)}
        >
          Make one pot for {category.name}
        </Button>
      )}
      <Dialog open={preview != null} onOpenChange={(open) => !open && setPreview(null)}>
        <DialogContent className="max-w-[calc(100vw-2rem)] sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Split {category.name}?</DialogTitle>
            <DialogDescription>
              Each subcategory gets its own pot, holding what it spent since envelopes started. {category.name} keeps
              its fills.
            </DialogDescription>
          </DialogHeader>
          <ul className="flex flex-col divide-y divide-border text-sm" aria-label="Balances after splitting">
            {(preview ?? []).map((p) => (
              <li key={p.category_id} className="flex justify-between py-1.5">
                <span>{p.category_name}</span>
                <span className={p.balance_cents < 0 ? "num text-critical" : "num text-ink-secondary"}>
                  {money(p.balance_cents)}
                </span>
              </li>
            ))}
          </ul>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setPreview(null)}>
              Cancel
            </Button>
            <Button
              disabled={busy}
              onClick={() => run(() => splitCategory(category.id), `${category.name}'s subcategories have their own pots now.`)}
            >
              Split
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function SheetHeader({ entry, month, onAutofill }) {
  const pot = entry.pot;
  return (
    <div className="flex flex-col gap-3 border-b border-border px-5 py-4 pr-10">
      <div className="flex flex-col gap-0.5">
        <DialogTitle className="text-base">{entry.name}</DialogTitle>
        {pot && <p className="text-xs text-ink-muted">{ruleCaption(pot)}</p>}
        {entry.coveredBy && <p className="text-xs text-ink-muted">Spends from {entry.coveredBy.name}</p>}
      </div>
      {pot ? (
        <PotFigures pot={pot} month={month} onAutofill={() => onAutofill(pot)} />
      ) : entry.income ? (
        <p className="num text-sm text-ink-secondary">
          Income: {money(entry.inCents ?? 0)} into To assign in {monthName(month)}
        </p>
      ) : (
        <p className="num text-sm text-ink-secondary">
          {money(entry.spentCents ?? 0)} spent in {monthName(month)}
        </p>
      )}
      {pot?.kind === "bills" && pot.bills?.length > 0 && (
        <BillBar
          label={`${entry.name} bills`}
          bills={pot.bills.map((b) => ({ id: b.id, name: b.name, amountCents: b.amount_cents, state: b.state }))}
          overCents={Math.max(0, pot.spent_cents - pot.rule.payments_cents)}
        />
      )}
    </div>
  );
}

function CategoriesLink() {
  return (
    <p className="border-t border-border px-5 py-3 text-sm">
      <Link to="/categories" className="text-accent hover:underline">
        Rename or move in Categories →
      </Link>
    </p>
  );
}

// What the sheet shows for a category: its pot, the pot it spends from, or
// none (it spends from To assign).
function entryFor(categoryId, envelopes, table) {
  const pot = envelopes.pots.find((p) => p.category_id === categoryId);
  if (pot) {
    const row = table?.rows.find((r) => r.type === "pot" && r.pot.category_id === categoryId);
    return { id: categoryId, name: row?.pot.label ?? pot.category_name, pot: { ...pot, label: row?.pot.label ?? pot.category_name } };
  }
  for (const p of envelopes.pots) {
    const spender = p.spenders?.find((s) => s.category_id === categoryId);
    if (spender) {
      return {
        id: categoryId,
        name: spender.category_name,
        spentCents: spender.spent_cents,
        coveredBy: { id: p.category_id, name: p.category_name },
      };
    }
  }
  const income = (envelopes.income ?? []).find((c) => c.category_id === categoryId);
  if (income) return { id: categoryId, name: income.category_name, inCents: income.in_cents, income: true };
  return null;
}

/**
 * One category's month in a sheet - see specs/budget-overview, "Budget
 * sheet": a pot's figures and rule, or what a category without one spent,
 * and the month's transactions. `categoryId` is null when closed.
 */
export function BudgetSheet({ categoryId, envelopes, table, categories, month, wide, onAutofill, onSaved, onChanged, onClose, onOpen }) {
  const entry = categoryId != null && envelopes?.started ? entryFor(categoryId, envelopes, table) : null;
  const category =
    entry && (categories.find((c) => c.id === entry.id) ?? { id: entry.id, name: entry.name, budget_kind: entry.pot?.kind ?? "none" });
  return (
    <Sheet open={entry != null} onClose={onClose} wide={wide}>
      {entry && (
        <SheetBody
          key={`${month}/${entry.id}`}
          entry={entry}
          category={category}
          month={month}
          startMonth={envelopes.start_month}
          categories={categories}
          onAutofill={onAutofill}
          onSaved={onSaved}
          onChanged={onChanged}
          onClose={onClose}
          onOpen={onOpen}
        />
      )}
    </Sheet>
  );
}
