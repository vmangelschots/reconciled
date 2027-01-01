import { Landmark, Plus, RotateCcw, Trash2, X } from "lucide-react";
import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import {
  removeCategoryBudget,
  removeCategoryLimit,
  setCategoryBudget,
  setCategoryLimit,
} from "../api/categories";
import { SHARES, billLine, bufferNeedsMaximum, capTooLow, toCents } from "../lib/budgetDraft";
import { cn } from "../lib/cn";
import { KIND_HINT, KIND_LABEL, MONTHLY_KINDS, YEARLY_KINDS, money } from "../lib/envelopes";
import { formatMoney } from "../lib/money";
import { currentMonth, monthLabel, monthName } from "../lib/months";
import { defaultInEffect } from "../lib/monthlyLimits";
import { hasRule, listed, ruleParts } from "../lib/ruleSummary";
import { parseAmount } from "../lib/sums";
import { formatShortMonth, historyValuesFor } from "../lib/yearlyBudgets";
import { Button } from "./ui/Button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "./ui/Dialog";
import { Input } from "./ui/Input";
import { useToast } from "./ui/Toast";

// The rule picker's groups - see the envelope-budgeting design, "Rule
// editor".
const GROUPS = [
  { label: "Every month", kinds: ["top_up", "add_monthly", "save_up"] },
  { label: "Towards a year or date", kinds: ["yearly", "target"] },
  { label: "Other", kinds: ["bills", "manual"] },
  { label: "Not a pot", kinds: ["income"] },
];

const MONTHS = Array.from({ length: 12 }, (_, i) => ({
  value: String(i + 1).padStart(2, "0"),
  label: new Date(Date.UTC(2025, i, 1)).toLocaleString(undefined, { month: "short", timeZone: "UTC" }),
}));

const selectClass =
  "h-9 rounded-md border border-border bg-surface px-2 text-sm text-ink-primary focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none";

// A buffer keeps its rule: its goal is the rule's maximum.
function canRemove(category) {
  return hasRule(category) && !category.is_reserve;
}

/** Why an action that is saved at once waits - see specs/budget-overview,
 * "Separate actions next to unsaved changes". */
export function SaveFirst() {
  return <span className="text-xs text-ink-muted">Save or cancel your changes first.</span>;
}

/**
 * Remove rule - see specs/budgets, "Removing a budget asks first". The pot
 * stays with its fills and balance; a dialog says what the rule holds that
 * goes, and a rule holding nothing goes at once, with Undo.
 */
export function RemoveRule({ category, onSaved, disabled = false, className }) {
  const [asking, setAsking] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const toast = useToast();
  if (!canRemove(category)) return null;
  const parts = ruleParts(category, true);
  const kind = category.budget_kind;

  async function remove() {
    setSubmitting(true);
    try {
      await removeCategoryBudget(category.id);
      // Nothing was held, so putting the rule back is all Undo needs.
      const undo =
        parts.length === 0
          ? {
              run: () => setCategoryBudget(category.id, { kind }),
              message: `${category.name} is ${KIND_LABEL[kind]} again.`,
            }
          : undefined;
      onSaved(category.id, true, `${category.name} has no rule now.`, undo);
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    } finally {
      setSubmitting(false);
      setAsking(false);
    }
  }

  const what = listed(parts);
  return (
    <>
      <Button
        type="button"
        size="sm"
        variant="ghost"
        className={cn("text-ink-secondary hover:text-critical", className)}
        disabled={submitting || disabled}
        onClick={() => (parts.length === 0 ? remove() : setAsking(true))}
      >
        <Trash2 className="h-4 w-4" aria-hidden="true" />
        Remove rule
      </Button>
      <Dialog open={asking} onOpenChange={setAsking}>
        <DialogContent className="max-w-[calc(100vw-2rem)] sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Remove {category.name}&apos;s rule?</DialogTitle>
            <DialogDescription>
              {what ? `${what[0].toUpperCase()}${what.slice(1)} will be removed. ` : ""}Its fills and balance stay, and
              it becomes a pot without a rule.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setAsking(false)}>
              Cancel
            </Button>
            <Button variant="destructive" disabled={submitting} onClick={remove}>
              Remove rule
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

// Bills: one line per bill - day, name, amount - edited in place, with the
// total. See specs/bill-budgets.
function BillLines({ lines, onChange }) {
  const total = lines.reduce((sum, line) => sum + (parseAmount(line.amount) || 0), 0);
  const update = (key, field, value) => onChange(lines.map((l) => (l.key === key ? { ...l, [field]: value } : l)));
  return (
    <div className="flex w-full flex-col gap-2">
      <ul className="flex flex-col gap-1.5" aria-label="Bills">
        {lines.map((line) => (
          <li key={line.key} className="flex items-center gap-2">
            <Input
              type="number"
              min="1"
              max="31"
              value={line.day}
              onChange={(e) => update(line.key, "day", e.target.value)}
              placeholder="day"
              aria-label="Day"
              className="w-16"
            />
            <Input
              value={line.name}
              onChange={(e) => update(line.key, "name", e.target.value)}
              placeholder="name"
              aria-label="Name"
              className="min-w-0 flex-1"
            />
            <Input
              inputMode="decimal"
              value={line.amount}
              onChange={(e) => update(line.key, "amount", e.target.value)}
              placeholder="amount"
              aria-label="Amount"
              className="w-24"
            />
            <Button
              type="button"
              size="sm"
              variant="ghost"
              aria-label={`Remove ${line.name || "bill"}`}
              onClick={() => onChange(lines.filter((l) => l.key !== line.key))}
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </Button>
          </li>
        ))}
      </ul>
      <span className="flex items-center justify-between gap-2">
        <Button type="button" size="sm" variant="ghost" onClick={() => onChange([...lines, billLine()])}>
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add bill
        </Button>
        <span className="num text-sm text-ink-secondary">{formatMoney(total)} a month</span>
      </span>
      <p className="text-xs text-ink-muted">Use the day a bill usually leaves your account.</p>
    </div>
  );
}

// A loan category's budget comes from its loans, so there is nothing to
// edit here - see specs/bill-budgets.
function LoanBudget({ loans }) {
  return (
    <p className="flex items-start gap-1.5 text-sm text-ink-secondary">
      <Landmark className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
      <span>
        Set by {loans.length === 1 ? "1 loan" : `${loans.length} loans`}:{" "}
        {loans.map((loan, i) => (
          <Fragment key={loan.account_id}>
            {i > 0 && ", "}
            <Link to={`/transactions/${loan.account_id}/schedule`} className="text-accent hover:underline">
              {loan.name}
            </Link>
          </Fragment>
        ))}
        . Change it on the loan pages.
      </span>
    </p>
  );
}

export function BudgetEditor(props) {
  if (props.category.loans?.length > 0) return <LoanBudget loans={props.category.loans} />;
  return <RuleEditor {...props} />;
}

function verbFor(kind, cents, month) {
  const amount = money(cents);
  if (kind === "add_monthly") return `adds ${amount} in ${monthName(month)}`;
  if (kind === "save_up") return `saves ${amount} in ${monthName(month)}`;
  return `tops up to ${amount} in ${monthName(month)}`;
}

/**
 * "While [buffer] is below its goal, fill [Half]": a monthly rule's
 * condition, saved with the rule. `value` is { reserveId, share, custom } or
 * null for none.
 */
function ConditionLine({ buffers, value, onChange }) {
  if (value == null) {
    return (
      <Button
        type="button"
        size="sm"
        variant="ghost"
        className="-ml-2 h-7 px-2 text-accent"
        onClick={() => onChange({ reserveId: String(buffers[0].id), share: "50", custom: "" })}
      >
        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
        Fill less while a buffer is below its goal
      </Button>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-2" aria-label="Condition">
      While
      <select
        className={cn(selectClass, "min-w-28")}
        value={value.reserveId}
        onChange={(e) => onChange({ ...value, reserveId: e.target.value })}
        aria-label="Buffer"
      >
        {buffers.map((b) => (
          <option key={b.id} value={b.id}>
            {b.name}
          </option>
        ))}
      </select>
      is below its goal, fill
      <select className={selectClass} value={value.share} onChange={(e) => onChange({ ...value, share: e.target.value })} aria-label="Fill">
        {SHARES.map((share) => (
          <option key={share.value} value={share.value}>
            {share.label}
          </option>
        ))}
      </select>
      {value.share === "custom" && (
        <span className="flex items-center gap-1">
          <Input
            inputMode="numeric"
            value={value.custom}
            onChange={(e) => onChange({ ...value, custom: e.target.value })}
            aria-label="Percentage"
            className="w-14 text-right"
          />
          %
        </span>
      )}
      <Button
        type="button"
        size="sm"
        variant="ghost"
        className="h-7 w-7 px-0 text-ink-muted"
        onClick={() => onChange(null)}
        aria-label="Remove the condition"
      >
        <X className="h-3.5 w-3.5" aria-hidden="true" />
      </Button>
    </span>
  );
}

/**
 * A pot's rule: a picker of the rules, No rule and Income, and a sentence
 * with the rule's fields - see specs/fill-rules and specs/budgets. Its
 * fields are the sheet's draft (`form`, see useBudgetDraft), saved with the
 * sheet's Save; `onSubmit` is Enter in a field. Remove rule and Use default
 * are saved at once, so they wait while the sheet has unsaved changes.
 * `amountCents` is the viewed month's amount (`ownMonth` when it is its own).
 */
function RuleEditor({ category, month, amountCents, ownMonth, startMonth, buffers = [], form, formRef, onSubmit, onSaved }) {
  const { draft, saved, changed, update, changeKind } = form;
  const { kind, amount, condition, cap, thisMonthOnly, dueDay, dueMonth, lines } = draft;
  const [submitting, setSubmitting] = useState(false);
  const toast = useToast();

  const thisYear = Number(currentMonth().slice(0, 4));
  const viewedYear = Number(month.slice(0, 4));
  const monthly = MONTHLY_KINDS.has(kind);
  const yearly = YEARLY_KINDS.has(kind);
  const cents = toCents(amount);
  const startYear = startMonth ? Number(startMonth.slice(0, 4)) : null;
  const startIndex = startMonth ? Number(startMonth.slice(5, 7)) : null;
  const prorated = kind === "yearly" && startYear === thisYear && startIndex > 1 && amount !== "";
  const pastValues = viewedYear < thisYear ? historyValuesFor(category.yearly_history, viewedYear) : null;
  const februaryMax = dueMonth === "02" ? 28 : 31;
  const offersCondition = monthly && buffers.length > 0;

  // The viewed month's own amount goes; it falls back to the default. The
  // toast's Undo puts the month's amount back.
  const defaultCents = defaultInEffect(category, month);
  const showUseDefault = ownMonth && MONTHLY_KINDS.has(saved.kind) && kind === saved.kind;
  async function useDefault() {
    setSubmitting(true);
    try {
      await removeCategoryLimit(category.id, month);
      onSaved(
        category.id,
        false,
        defaultCents == null
          ? `${category.name} has no amount in ${monthName(month)}.`
          : `${category.name} ${verbFor(saved.kind, defaultCents, month)}.`,
        {
          run: () => setCategoryLimit(category.id, { month, limit_cents: amountCents }),
          message: `${category.name} ${verbFor(saved.kind, amountCents, month)} again.`,
        },
      );
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    } finally {
      setSubmitting(false);
    }
  }

  const amountInput = (label = "Amount") => (
    <Input inputMode="decimal" value={amount} onChange={(e) => update({ amount: e.target.value })} aria-label={label} className="w-28" />
  );

  return (
    <form ref={formRef} onSubmit={onSubmit} className="flex flex-col gap-3" aria-label={`Rule for ${category.name}`}>
      <label className="flex flex-col gap-1 text-xs font-medium tracking-wide text-ink-muted uppercase">
        Rule
        <select className={selectClass} value={kind} onChange={(e) => changeKind(e.target.value)} aria-label="Rule">
          {GROUPS.map((group) => (
            <optgroup key={group.label} label={group.label}>
              {group.kinds.map((k) => (
                <option key={k} value={k}>
                  {KIND_LABEL[k]}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </label>
      {/* No rule and Income explain themselves below. */}
      {kind !== "manual" && kind !== "income" && <p className="-mt-1 text-xs text-ink-muted">{KIND_HINT[kind]}.</p>}

      <div className="flex flex-col items-start gap-3 text-sm text-ink-secondary">
        {kind === "top_up" && (
          <span className="flex items-center gap-2">
            Top up to €{amountInput()} each month
          </span>
        )}
        {kind === "add_monthly" && (
          <span className="flex items-center gap-2">
            Add €{amountInput()} each month
          </span>
        )}
        {kind === "save_up" && (
          <span className="flex flex-wrap items-center gap-2">
            Add €{amountInput()} each month, up to €
            <Input inputMode="decimal" value={cap} onChange={(e) => update({ cap: e.target.value })} aria-label="Maximum" className="w-28" />
          </span>
        )}
        {capTooLow(draft) && <p className="-mt-2 text-xs text-critical">The maximum can&apos;t be below {money(cents)}.</p>}
        {kind === "yearly" && (
          <span className="flex items-center gap-2">
            €{amountInput()} a year
          </span>
        )}
        {kind === "target" && (
          <span className="flex flex-wrap items-center gap-2">
            €{amountInput()} by
            <Input
              type="number"
              min="1"
              max={februaryMax}
              value={dueDay}
              onChange={(e) => update({ dueDay: e.target.value })}
              aria-label="Due day"
              className="w-16"
            />
            <select className={selectClass} value={dueMonth} onChange={(e) => update({ dueMonth: e.target.value })} aria-label="Due month">
              <option value="" disabled>
                Month
              </option>
              {MONTHS.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
            every year
          </span>
        )}
        {kind === "bills" && <BillLines lines={lines} onChange={(next) => update({ lines: next })} />}
        {kind === "bills" && (
          <p className="text-xs text-ink-muted">Changes apply from {monthLabel(month)} on; earlier months keep theirs.</p>
        )}
        {kind === "manual" && <p>Type in Filled, move money in, or let Fill all cover what it spent.</p>}
        {kind === "income" && <p>Money in {category.name} goes straight to To assign.</p>}
        {showUseDefault && (
          <p className="-mt-2 flex items-center gap-1 text-xs text-ink-muted">
            {monthName(month)} only ·
            <Button type="button" size="sm" variant="ghost" className="h-7 px-2 text-accent" disabled={submitting || changed} onClick={useDefault}>
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              {defaultCents == null ? `Remove ${monthName(month)}'s amount` : `Use default (${money(defaultCents)})`}
            </Button>
          </p>
        )}
        {offersCondition && <ConditionLine buffers={buffers} value={condition} onChange={(next) => update({ condition: next })} />}
        {bufferNeedsMaximum(draft) && (
          <p className="text-xs text-warning">
            {category.name} is a buffer, which saves up to a goal. Unmark it as a buffer first.
          </p>
        )}
        {monthly && (
          <label className="flex items-center gap-1.5 whitespace-nowrap">
            <input type="checkbox" checked={thisMonthOnly} onChange={(e) => update({ thisMonthOnly: e.target.checked })} />
            Only for {monthName(month)}
          </label>
        )}
      </div>
      {yearly && (
        <p className={cn("text-xs", pastValues ? "text-warning" : "text-ink-muted")}>
          {prorated &&
            Number.isFinite(cents) &&
            `${thisYear}: ${formatMoney(Math.floor((cents * (13 - startIndex)) / 12))} (from ${formatShortMonth(startMonth)}). `}
          Applies to {thisYear} and later.
          {pastValues && ` ${viewedYear} stays ${formatMoney(pastValues.amount_cents)}.`}
        </p>
      )}
      <span className="flex flex-wrap items-center gap-2">
        <RemoveRule category={category} onSaved={onSaved} disabled={changed} className="-ml-3" />
        {changed && (showUseDefault || canRemove(category)) && <SaveFirst />}
      </span>
      {/* Lets Enter in a field save; the button is in the sheet's bar. */}
      <button type="submit" hidden />
    </form>
  );
}
