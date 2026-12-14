import { Landmark, Plus, RotateCcw, Trash2, X } from "lucide-react";
import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import {
  getPotRemoval,
  removeCategoryBudget,
  removeCategoryLimit,
  setCategoryBills,
  setCategoryBudget,
  setCategoryLimit,
  updateCategory,
} from "../api/categories";
import { cn } from "../lib/cn";
import { BUFFER_KINDS, KIND_HINT, KIND_LABEL, MONTHLY_KINDS, YEARLY_KINDS, money } from "../lib/envelopes";
import { formatMoney } from "../lib/money";
import { currentMonth, monthLabel, monthName } from "../lib/months";
import { defaultInEffect } from "../lib/monthlyLimits";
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

function toCents(text) {
  return parseAmount(text) ?? NaN;
}

function centsText(cents) {
  return cents == null ? "" : String(cents / 100);
}

function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many}`;
}

function listed(names) {
  return names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
}

// A pot with a fill rule: not a pot without one, not Income.
function hasRule(category) {
  const kind = category.budget_kind ?? "manual";
  return kind !== "manual" && kind !== "income";
}

// What a category's saved rule holds, as phrases ("the €400 rule", "1
// month amount"), for saying what switching or removing deletes.
function ruleParts(category, removing = false) {
  const kind = category.budget_kind ?? "manual";
  if (MONTHLY_KINDS.has(kind)) {
    const { default_cents: defaultCents, override_count: overrides = 0 } = category.monthly_limits ?? {};
    return [
      defaultCents != null && (removing ? `the ${money(defaultCents)} amount` : `the ${money(defaultCents)} monthly amount`),
      overrides > 0 && plural(overrides, "month amount", "month amounts"),
    ].filter(Boolean);
  }
  if (kind === "bills") {
    const count = category.bills?.length ?? 0;
    return count > 0 ? [`its ${plural(count, "bill", "bills")}`] : [];
  }
  if (YEARLY_KINDS.has(kind)) return category.yearly_history?.length ? ["its yearly amount and history"] : [];
  return [];
}

// What switching rule would remove, as a sentence, or null - see
// specs/budgets, "Switching to or from monthly drops the old amounts".
function droppedSentence(category, kind) {
  const from = category.budget_kind ?? "manual";
  if (from === kind) return null;
  if (MONTHLY_KINDS.has(from) && MONTHLY_KINDS.has(kind)) return null;
  if (YEARLY_KINDS.has(from) && YEARLY_KINDS.has(kind)) return null;
  const parts = ruleParts(category);
  if (parts.length === 0) return null;
  return `Switching ${category.name} to ${KIND_LABEL[kind]} removes ${listed(parts)}. Its fills and balance stay.`;
}

/**
 * Remove rule - see specs/budgets, "Removing a budget asks first". The pot
 * stays with its fills and balance; a dialog says what the rule holds that
 * goes, and a rule holding nothing goes at once, with Undo.
 */
export function RemoveRule({ category, onSaved, className }) {
  const [asking, setAsking] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const toast = useToast();
  // A buffer keeps its rule: its goal is the rule's maximum.
  if (!hasRule(category) || category.is_reserve) return null;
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
        disabled={submitting}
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

let nextKey = 0;

function billLine(bill) {
  nextKey += 1;
  return bill
    ? { key: nextKey, id: bill.id, name: bill.name, day: String(bill.day), amount: centsText(bill.amount_cents) }
    : { key: nextKey, id: null, name: "", day: "", amount: "" };
}

const isBlank = (line) => !line.name.trim() && !line.day && !line.amount;

// Why a bill line can't be saved, or null.
function billProblem(line) {
  const day = Number(line.day);
  if (!line.name.trim()) return "Give each bill a name.";
  if (!Number.isInteger(day) || day < 1 || day > 31) return "A bill's day is from 1 to 31.";
  if (!(toCents(line.amount) > 0)) return "Give each bill an amount.";
  return null;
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

// The shares a pot can fill while a buffer is below its goal - see
// specs/budget-overview, "Editing a condition in the rule editor".
const SHARES = [
  { value: "50", label: "Half" },
  { value: "25", label: "A quarter" },
  { value: "0", label: "Nothing" },
  { value: "custom", label: "Custom" },
];

function shareOf(percent) {
  return SHARES.some((s) => s.value === String(percent)) ? String(percent) : "custom";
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

// The condition the line holds, as the API takes it, or undefined when its
// percentage isn't 0-99.
function conditionValue(line) {
  if (line == null) return null;
  const text = line.share === "custom" ? line.custom.trim() : line.share;
  if (!/^\d{1,2}$/.test(text)) return undefined;
  return { reserve_id: Number(line.reserveId), percent: Number(text) };
}

/**
 * A pot's rule: a picker of the rules, No rule and Income, and a sentence with the rule's fields - see
 * specs/fill-rules and specs/budgets. `amountCents` is the viewed month's
 * amount for the monthly rules (`ownMonth` when it is the month's own),
 * `bills` the viewed month's bills.
 */
function RuleEditor({
  category,
  month,
  amountCents,
  capCents,
  ownMonth,
  startMonth,
  bills,
  buffers = [],
  markBuffer = false,
  onSaved,
  onCancel,
}) {
  const initialKind = category.budget_kind ?? "manual";
  // Marking a pot without a maximum as a buffer starts it on Save up to -
  // see specs/budget-overview, "Marking a buffer in the budget sheet".
  const startKind = markBuffer && !BUFFER_KINDS.has(initialKind) ? "save_up" : initialKind;
  const [kind, setKind] = useState(startKind);
  const yearlyAmount = category.yearly?.amount_cents;
  const [amount, setAmount] = useState(
    centsText(
      MONTHLY_KINDS.has(initialKind) && MONTHLY_KINDS.has(startKind)
        ? amountCents
        : YEARLY_KINDS.has(startKind)
          ? yearlyAmount
          : null,
    ),
  );
  const saved = category.condition;
  const initialCondition = saved
    ? {
        reserveId: String(saved.reserve_id),
        share: shareOf(saved.percent),
        custom: shareOf(saved.percent) === "custom" ? String(saved.percent) : "",
      }
    : null;
  const [condition, setCondition] = useState(initialCondition);
  const [cap, setCap] = useState(centsText(capCents ?? category.monthly_limits?.cap_cents));
  // A month with its own amount is edited as that month, not the default.
  const [thisMonthOnly, setThisMonthOnly] = useState(Boolean(ownMonth) && MONTHLY_KINDS.has(initialKind));
  const [dueDay, setDueDay] = useState(category.yearly?.due ? String(Number(category.yearly.due.slice(3))) : "");
  const [dueMonth, setDueMonth] = useState(category.yearly?.due?.slice(0, 2) ?? "");
  const [lines, setLines] = useState(() => (bills ?? category.bills ?? []).map(billLine));
  const [confirming, setConfirming] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const toast = useToast();

  const thisYear = Number(currentMonth().slice(0, 4));
  const viewedYear = Number(month.slice(0, 4));
  const monthly = MONTHLY_KINDS.has(kind);
  const yearly = YEARLY_KINDS.has(kind);
  const cents = toCents(amount);
  const capValue = toCents(cap);
  const capTooLow = kind === "save_up" && cap !== "" && Number.isFinite(capValue) && Number.isFinite(cents) && capValue < cents;
  const startYear = startMonth ? Number(startMonth.slice(0, 4)) : null;
  const startIndex = startMonth ? Number(startMonth.slice(5, 7)) : null;
  const prorated = kind === "yearly" && startYear === thisYear && startIndex > 1 && amount !== "";
  const pastValues = viewedYear < thisYear ? historyValuesFor(category.yearly_history, viewedYear) : null;
  const februaryMax = dueMonth === "02" ? 28 : 31;
  // A buffer's goal is its rule's maximum, so it keeps Save up to or Top up
  // to - see specs/envelopes, "Buffer pots".
  const bufferNeedsMaximum = category.is_reserve && !BUFFER_KINDS.has(kind);
  const offersCondition = monthly && buffers.length > 0;
  const conditionSent = offersCondition ? conditionValue(condition) : undefined;
  const conditionChanged =
    offersCondition && JSON.stringify(conditionSent) !== JSON.stringify(conditionValue(initialCondition));

  // Between the monthly rules the amount carries over; crossing to or from
  // a yearly one starts from that kind's own amount.
  function changeKind(next) {
    if (MONTHLY_KINDS.has(next) !== MONTHLY_KINDS.has(kind) || YEARLY_KINDS.has(next) !== YEARLY_KINDS.has(kind)) {
      const own = MONTHLY_KINDS.has(next)
        ? MONTHLY_KINDS.has(initialKind)
          ? amountCents
          : null
        : YEARLY_KINDS.has(next)
          ? yearlyAmount
          : null;
      setAmount(centsText(own));
    }
    if (next === "bills" && lines.length === 0) setLines([billLine()]);
    setKind(next);
  }

  async function save() {
    setSubmitting(true);
    try {
      if (kind === "bills") {
        if (initialKind !== "bills") await setCategoryBudget(category.id, { kind });
        await setCategoryBills(
          category.id,
          lines
            .filter((line) => !isBlank(line))
            .map((line) => ({
              ...(line.id != null && { id: line.id }),
              name: line.name.trim(),
              day: Number(line.day),
              amount_cents: toCents(line.amount),
            })),
          month,
        );
      } else if (kind === "manual" || kind === "income") {
        await setCategoryBudget(category.id, { kind });
      } else if (monthly && thisMonthOnly) {
        // The rule switches (Save up to with its maximum) and only the
        // viewed month gets the amount.
        if (kind !== initialKind || kind === "save_up") {
          await setCategoryBudget(category.id, {
            kind,
            ...(kind === "save_up" && { amount_cents: amountCents ?? cents, cap_cents: capValue }),
            condition: conditionSent,
          });
        } else if (conditionChanged) {
          await setCategoryBudget(category.id, { kind, condition: conditionSent });
        }
        await setCategoryLimit(category.id, { month, limit_cents: cents });
      } else if (monthly && kind === initialKind && kind !== "save_up") {
        await setCategoryLimit(category.id, { month: null, limit_cents: cents, in_effect: month });
        if (conditionChanged) await setCategoryBudget(category.id, { kind, condition: conditionSent });
      } else if (monthly) {
        await setCategoryBudget(category.id, {
          kind,
          amount_cents: cents,
          cap_cents: kind === "save_up" ? capValue : undefined,
          condition: conditionSent,
        });
      } else {
        const due = kind === "target" ? `${dueMonth}-${String(dueDay).padStart(2, "0")}` : undefined;
        await setCategoryBudget(category.id, { kind, amount_cents: cents, due });
      }
      if (markBuffer && BUFFER_KINDS.has(kind)) {
        await updateCategory(category.id, { is_reserve: true });
        onSaved(category.id, kind !== initialKind, `${category.name} is a buffer now.`);
      } else {
        onSaved(category.id, kind !== initialKind);
      }
    } catch (e) {
      toast.error(e.data?.detail ?? (e.data ? Object.values(e.data).flat().join(" ") : e.message));
    } finally {
      setSubmitting(false);
      setConfirming(null);
    }
  }

  // The viewed month's own amount goes; it falls back to the default. The
  // toast's Undo puts the month's amount back.
  const defaultCents = defaultInEffect(category, month);
  const showUseDefault = ownMonth && MONTHLY_KINDS.has(initialKind) && kind === initialKind;
  async function useDefault() {
    setSubmitting(true);
    try {
      await removeCategoryLimit(category.id, month);
      onSaved(
        category.id,
        false,
        defaultCents == null
          ? `${category.name} has no amount in ${monthName(month)}.`
          : `${category.name} ${verbFor(initialKind, defaultCents, month)}.`,
        {
          run: () => setCategoryLimit(category.id, { month, limit_cents: amountCents }),
          message: `${category.name} ${verbFor(initialKind, amountCents, month)} again.`,
        },
      );
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (kind === initialKind && (kind === "manual" || kind === "income")) {
      onCancel?.();
      return;
    }
    if (kind === "income") {
      // Its fills go and its balance is To assign's again - see "Income
      // categories".
      try {
        const removal = await getPotRemoval(category.id);
        if (removal.fill_count > 0 || removal.balance_cents !== 0) {
          const balance = removal.balance_cents;
          setConfirming(
            `Making ${category.name} Income removes its ${plural(removal.fill_count, "fill", "fills")}. ` +
              (balance > 0
                ? `${money(balance)} goes back to To assign.`
                : balance < 0
                  ? `To assign goes down by ${money(-balance)}.`
                  : "Nothing goes back to To assign."),
          );
          return;
        }
      } catch (e) {
        toast.error(e.data?.detail ?? e.message);
        return;
      }
      save();
      return;
    }
    if ((monthly || yearly) && (amount === "" || !Number.isFinite(cents) || cents < 0)) {
      toast.error("Give the rule an amount.");
      return;
    }
    if (kind === "save_up" && (cap === "" || !Number.isFinite(capValue))) {
      toast.error("Save up to needs a maximum.");
      return;
    }
    if (capTooLow || bufferNeedsMaximum) return;
    if (offersCondition && conditionSent === undefined) {
      toast.error("Give a percentage from 0 to 99.");
      return;
    }
    if (kind === "target" && (!dueDay || !dueMonth)) {
      toast.error("Pick the day and month it is due.");
      return;
    }
    if (kind === "bills") {
      const problem = lines.filter((line) => !isBlank(line)).map(billProblem).find(Boolean);
      if (problem) {
        toast.error(problem);
        return;
      }
    }
    const dropped = droppedSentence(category, kind);
    if (dropped) {
      setConfirming(dropped);
      return;
    }
    save();
  }

  const amountInput = (label = "Amount") => (
    <Input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} aria-label={label} className="w-28" />
  );

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3" aria-label={`Rule for ${category.name}`}>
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
            <Input inputMode="decimal" value={cap} onChange={(e) => setCap(e.target.value)} aria-label="Maximum" className="w-28" />
          </span>
        )}
        {capTooLow && <p className="-mt-2 text-xs text-critical">The maximum can&apos;t be below {money(cents)}.</p>}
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
              onChange={(e) => setDueDay(e.target.value)}
              aria-label="Due day"
              className="w-16"
            />
            <select className={selectClass} value={dueMonth} onChange={(e) => setDueMonth(e.target.value)} aria-label="Due month">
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
        {kind === "bills" && <BillLines lines={lines} onChange={setLines} />}
        {kind === "bills" && (
          <p className="text-xs text-ink-muted">Changes apply from {monthLabel(month)} on; earlier months keep theirs.</p>
        )}
        {kind === "manual" && <p>Type in Filled, move money in, or let Fill all cover what it spent.</p>}
        {kind === "income" && <p>Money in {category.name} goes straight to To assign.</p>}
        {showUseDefault && (
          <p className="-mt-2 flex items-center gap-1 text-xs text-ink-muted">
            {monthName(month)} only ·
            <Button type="button" size="sm" variant="ghost" className="h-7 px-2 text-accent" disabled={submitting} onClick={useDefault}>
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              {defaultCents == null ? `Remove ${monthName(month)}'s amount` : `Use default (${money(defaultCents)})`}
            </Button>
          </p>
        )}
        {offersCondition && <ConditionLine buffers={buffers} value={condition} onChange={setCondition} />}
        {bufferNeedsMaximum && (
          <p className="text-xs text-warning">
            {category.name} is a buffer, which saves up to a goal. Unmark it as a buffer first.
          </p>
        )}
        {monthly && (
          <label className="flex items-center gap-1.5 whitespace-nowrap">
            <input type="checkbox" checked={thisMonthOnly} onChange={(e) => setThisMonthOnly(e.target.checked)} />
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
      <span className="flex flex-wrap items-center justify-between gap-2">
        {hasRule(category) ? <RemoveRule category={category} onSaved={onSaved} /> : <span />}
        <span className="flex gap-2">
          <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="submit" size="sm" disabled={submitting || capTooLow || bufferNeedsMaximum}>
            Save
          </Button>
        </span>
      </span>

      <Dialog open={confirming != null} onOpenChange={(open) => !open && setConfirming(null)}>
        <DialogContent className="max-w-[calc(100vw-2rem)] sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Switch to {KIND_LABEL[kind]}?</DialogTitle>
            <DialogDescription>{confirming}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setConfirming(null)}>
              Cancel
            </Button>
            <Button disabled={submitting} onClick={save}>
              Switch to {KIND_LABEL[kind]}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </form>
  );
}
