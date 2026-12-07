import { AlertTriangle, Plus, RotateCcw, Trash2, X } from "lucide-react";
import { useState } from "react";
import { removePlanBudget, setPlanBills, setPlanBudget } from "../api/plans";
import { cn } from "../lib/cn";
import { formatMoney, formatMoneyWhole as whole } from "../lib/money";
import { AMOUNT_KINDS, KIND_NAME, longMonth, shortMonth } from "../lib/yearPlans";
import { Button } from "./ui/Button";
import { Input } from "./ui/Input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/Select";
import { useToast } from "./ui/Toast";

// The rules, as the month view's rule editor groups them.
const GROUPS = [
  { label: "Every month", kinds: ["top_up", "add_monthly", "save_up"] },
  { label: "For the year", kinds: ["yearly", "target"] },
  { label: "Other", kinds: ["bills", "manual"] },
];
const isMonthly = (kind) => AMOUNT_KINDS.includes(kind);
const selectClass =
  "h-9 w-full rounded-md border border-border bg-surface px-2 text-sm text-ink-primary focus-visible:ring-2 focus-visible:ring-accent focus-visible:outline-none";
const MONTH_NUMBERS = Array.from({ length: 12 }, (_, i) => i + 1);

function toCents(text) {
  return Math.round(parseFloat(text || "0") * 100);
}

function centsText(cents) {
  return cents == null ? "" : String(cents / 100);
}

let nextKey = 0;
function billLine(bill, fromMonth) {
  nextKey += 1;
  return {
    key: nextKey,
    name: bill?.name ?? "",
    day: bill ? String(bill.day) : "",
    amount: bill ? centsText(bill.amount_cents) : "",
    from: String(bill ? Math.max(bill.from_month, fromMonth) : fromMonth),
    until: bill?.until_month != null ? String(bill.until_month) : "on",
  };
}

const isBlank = (line) => !line.name.trim() && !line.day && !line.amount;

function billProblem(line) {
  const day = Number(line.day);
  if (!line.name.trim()) return "Give each bill a name.";
  if (!Number.isInteger(day) || day < 1 || day > 31) return "A bill's day is from 1 to 31.";
  if (!(toCents(line.amount) > 0)) return "Give each bill an amount.";
  if (line.until !== "on" && Number(line.until) < Number(line.from)) return "A bill can't end before it starts.";
  return null;
}

function MonthSelect({ value, onChange, months, label, keepsGoing = false }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger className="h-8 w-28" aria-label={label}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {keepsGoing && <SelectItem value="on">keeps going</SelectItem>}
        {months.map((m) => (
          <SelectItem key={m} value={String(m)}>
            {keepsGoing ? `until ${shortMonth(m)}` : `from ${shortMonth(m)}`}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

// A draft's bills: day, name, amount, and the months of the year each counts
// in - see specs/year-plans, "Bills in a draft".
function PlanBillLines({ lines, fromMonth, onChange }) {
  const covered = MONTH_NUMBERS.filter((m) => m >= fromMonth);
  const update = (key, field, value) => onChange(lines.map((l) => (l.key === key ? { ...l, [field]: value } : l)));
  const total = lines.reduce((sum, line) => sum + (toCents(line.amount) || 0), 0);
  return (
    <div className="flex w-full flex-col gap-2">
      <ul className="flex flex-col gap-2" aria-label="Bills">
        {lines.map((line) => (
          <li key={line.key} className="flex flex-col gap-1.5 rounded-lg bg-surface-2 p-2">
            <span className="flex items-center gap-2">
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
                type="number"
                step="0.01"
                min="0"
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
            </span>
            <span className="flex flex-wrap items-center gap-2">
              <MonthSelect value={line.from} onChange={(v) => update(line.key, "from", v)} months={covered} label="First month" />
              <MonthSelect
                value={line.until}
                onChange={(v) => update(line.key, "until", v)}
                months={covered}
                label="Last month"
                keepsGoing
              />
            </span>
          </li>
        ))}
      </ul>
      <span className="flex items-center justify-between gap-2">
        <Button type="button" size="sm" variant="ghost" onClick={() => onChange([...lines, billLine(null, fromMonth)])}>
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add bill
        </Button>
        <span className="num text-sm text-ink-secondary">{formatMoney(total)} a month</span>
      </span>
    </div>
  );
}

const NO_SPINNER = "[appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none";

// The months before the from month, as one line: "Jan–Jun: real budget, €650".
function realBudgetLine(realMonths, fromMonth) {
  const values = realMonths.slice(0, fromMonth - 1);
  const span = fromMonth === 2 ? shortMonth(1) : `${shortMonth(1)}–${shortMonth(fromMonth - 1)}`;
  const same = values.every((v) => v === values[0]);
  if (!same) return `${span}: real budget`;
  return `${span}: real budget, ${values[0] == null ? "none" : whole(values[0])}`;
}

// The months the draft covers, four to a row: a month's own amount, or the
// default shown in grey. The months before the from month are the real
// budget's, on one line; any amounts the draft kept for them are marked as
// not applying - see specs/year-plans, "Month exceptions in a draft" and
// "Moving the from month".
function MonthGrid({ months, realMonths, kept, fromMonth, defaultText, onChange }) {
  const keptMonths = Object.entries(kept ?? {}).map(([m, cents]) => [Number(m), cents]).sort((x, y) => x[0] - y[0]);
  return (
    <div className="flex flex-col gap-1.5">
      {fromMonth > 1 && <p className="text-xs text-ink-muted">{realBudgetLine(realMonths, fromMonth)}</p>}
      {keptMonths.length > 0 && (
        <p className="text-xs text-ink-muted">
          {keptMonths.map(([m, cents]) => `${shortMonth(m)} ${whole(cents)}`).join(", ")} won&apos;t apply: before {longMonth(fromMonth)}.
        </p>
      )}
      <div className="grid grid-cols-4 gap-1.5" role="group" aria-label="Amount per month">
        {MONTH_NUMBERS.filter((m) => m >= fromMonth).map((m) => {
          const own = months[m] ?? "";
          const exception = own !== "" && own !== defaultText;
          return (
            <label
              key={m}
              className={cn(
                "flex flex-col gap-0.5 rounded-lg px-2 py-1.5 text-xs text-ink-muted",
                exception ? "bg-draft-tint ring-2 ring-draft" : "bg-surface ring-1 ring-border",
              )}
            >
              <span className="flex items-center justify-between">
                {shortMonth(m)}
                {exception && (
                  <button
                    type="button"
                    aria-label={`Reset ${longMonth(m)}`}
                    className="text-ink-muted hover:text-ink-primary"
                    onClick={(e) => {
                      e.preventDefault();
                      onChange({ ...months, [m]: "" });
                    }}
                  >
                    <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  </button>
                )}
              </span>
              <input
                type="number"
                step="0.01"
                min="0"
                value={own}
                placeholder={defaultText}
                aria-label={longMonth(m)}
                onChange={(e) => onChange({ ...months, [m]: e.target.value })}
                className={cn(
                  "num h-6 w-full min-w-0 bg-transparent text-sm outline-none placeholder:text-ink-secondary",
                  NO_SPINNER,
                  exception ? "font-medium text-draft-ink" : "text-ink-primary",
                )}
              />
            </label>
          );
        })}
      </div>
    </div>
  );
}

/**
 * Edits one category's budget in a draft: the budget editor's kinds, plus
 * the months of the year and bills that start or end within it. Saving
 * writes to the draft only - see specs/year-plans.
 */
export function PlanBudgetEditor({ plan, row, onSaved, onCancel }) {
  const toast = useToast();
  const fromMonth = plan.from_month;
  const initialKind = row.kind === "none" || row.kind === "monthly" ? "top_up" : row.kind;
  const [kind, setKind] = useState(initialKind);
  const [amount, setAmount] = useState(
    centsText(isMonthly(initialKind) ? row.default_cents : ["bills", "manual"].includes(initialKind) ? null : row.amount_cents),
  );
  const [cap, setCap] = useState(centsText(row.cap_cents));
  const [months, setMonths] = useState(() =>
    Object.fromEntries(Object.entries(row.exceptions ?? {}).map(([m, cents]) => [Number(m), centsText(cents)])),
  );
  const [showMonths, setShowMonths] = useState(Object.keys(row.exceptions ?? {}).length > 0);
  const [dueDay, setDueDay] = useState(row.due ? String(Number(row.due.slice(3))) : "");
  const [dueMonth, setDueMonth] = useState(row.due ? row.due.slice(0, 2) : "");
  const [lines, setLines] = useState(() => (row.kind === "bills" ? row.bills.map((b) => billLine(b, fromMonth)) : []));
  const [saving, setSaving] = useState(false);

  const realKind = row.current?.kind ?? row.kind;
  const switching = realKind !== "none" && kind !== realKind;
  // Switching within the monthly rules, or between the yearly ones, drops nothing.
  const betweenYearly = ["yearly", "target"].includes(realKind) && ["yearly", "target"].includes(kind);
  const betweenMonthly = isMonthly(realKind) && isMonthly(kind);
  const capProblem =
    kind === "save_up" && cap !== "" && amount !== "" && toCents(cap) < toCents(amount)
      ? `The maximum can't be below ${whole(toCents(amount))}.`
      : null;

  function changeKind(next) {
    if (isMonthly(next) !== isMonthly(kind)) {
      setAmount(centsText(isMonthly(next) ? row.default_cents : row.amount_cents));
    }
    if (next === "bills" && lines.length === 0) setLines([billLine(null, fromMonth)]);
    setKind(next);
  }

  async function save(event) {
    event.preventDefault();
    try {
      setSaving(true);
      if (kind === "bills") {
        const kept = lines.filter((l) => !isBlank(l));
        const problem = kept.map(billProblem).find(Boolean);
        if (problem) {
          toast.error(problem);
          return;
        }
        await setPlanBills(
          plan.id,
          row.category_id,
          kept.map((l) => ({
            name: l.name.trim(),
            day: Number(l.day),
            amount_cents: toCents(l.amount),
            from_month: Number(l.from),
            until_month: l.until === "on" ? null : Number(l.until),
          })),
        );
      } else if (kind === "manual") {
        await setPlanBudget(plan.id, row.category_id, { kind });
      } else {
        if (amount === "") {
          toast.error(isMonthly(kind) ? "A monthly budget needs an amount." : "A yearly budget needs an amount.");
          return;
        }
        if (kind === "save_up" && cap === "") {
          toast.error("Save up to needs a maximum.");
          return;
        }
        if (kind === "target" && (!dueDay || !dueMonth)) {
          toast.error("Pick the day and month it is due.");
          return;
        }
        const cents = toCents(amount);
        const data =
          isMonthly(kind)
            ? {
                kind,
                default_cents: cents,
                ...(kind === "save_up" && { cap_cents: toCents(cap) }),
                months: Object.fromEntries(
                  Object.entries(months)
                    .filter(([m, text]) => Number(m) >= fromMonth && text !== "")
                    .map(([m, text]) => [m, toCents(text)]),
                ),
              }
            : { kind, amount_cents: cents, ...(kind === "target" && { due: `${dueMonth}-${String(dueDay).padStart(2, "0")}` }) };
        await setPlanBudget(plan.id, row.category_id, data);
      }
      onSaved(`${row.category_name} saved to ${plan.name}.`);
    } catch (e) {
      toast.error(e.data?.detail ?? (e.data ? Object.values(e.data).flat().join(" ") : e.message));
    } finally {
      setSaving(false);
    }
  }

  async function removeBudget() {
    try {
      await removePlanBudget(plan.id, row.category_id);
      onSaved(`${row.category_name} has no rule in ${plan.name}.`);
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    }
  }

  return (
    <form onSubmit={save} className="flex flex-col gap-3" aria-label={`Budget for ${row.category_name} in ${plan.name}`}>
      <label className="flex flex-col gap-1.5 text-sm text-ink-secondary">
        Rule
        <select className={selectClass} value={kind} onChange={(e) => changeKind(e.target.value)} aria-label="Rule">
          {GROUPS.map((g) => (
            <optgroup key={g.label} label={g.label}>
              {g.kinds.map((k) => (
                <option key={k} value={k}>
                  {KIND_NAME[k]}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
      </label>
      {switching && !betweenYearly && !betweenMonthly && (

        <p className="flex items-start gap-1.5 text-xs text-warning" role="note">
          <AlertTriangle className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            Applying this switches {row.category_name} to {KIND_NAME[kind]} for every month, earlier ones included,
            and its {KIND_NAME[realKind]} amounts go.
          </span>
        </p>
      )}
      {kind === "bills" ? (
        <PlanBillLines lines={lines} fromMonth={fromMonth} onChange={setLines} />
      ) : kind === "manual" ? (
        <p className="text-sm text-ink-muted">Filled by hand each month; it plans nothing for the year.</p>
      ) : (
        <label className="flex items-center gap-2 text-sm text-ink-secondary">
          <Input
            type="number"
            step="0.01"
            min="0"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            placeholder="amount"
            aria-label="Amount"
            className="w-28"
          />
          {kind === "top_up" ? "a month, topped up to" : isMonthly(kind) ? "a month" : kind === "yearly" ? "a year" : null}
        </label>
      )}
      {kind === "save_up" && (
        <label className="flex flex-col gap-1 text-sm text-ink-secondary">
          <span className="flex items-center gap-2">
            up to
            <Input
              type="number"
              step="0.01"
              min="0"
              value={cap}
              onChange={(e) => setCap(e.target.value)}
              placeholder="maximum"
              aria-label="Maximum"
              className="w-28"
            />
          </span>
          {capProblem && <span className="text-xs text-critical">{capProblem}</span>}
        </label>
      )}
      {kind === "target" && (
        <span className="flex items-center gap-2 text-sm text-ink-secondary">
          due
          <Input
            type="number"
            min="1"
            max={dueMonth === "02" ? 28 : 31}
            value={dueDay}
            onChange={(e) => setDueDay(e.target.value)}
            aria-label="Due day"
            className="w-16"
          />
          <Select value={dueMonth} onValueChange={setDueMonth}>
            <SelectTrigger className="w-24" aria-label="Due month">
              <SelectValue placeholder="Month" />
            </SelectTrigger>
            <SelectContent>
              {MONTH_NUMBERS.map((m) => (
                <SelectItem key={m} value={String(m).padStart(2, "0")}>
                  {shortMonth(m)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </span>
      )}
      {isMonthly(kind) &&
        (showMonths ? (
          <MonthGrid
            months={months}
            realMonths={row.months}
            kept={row.kept}
            fromMonth={fromMonth}
            defaultText={amount}
            onChange={setMonths}
          />
        ) : (
          <button type="button" className="self-start text-sm text-draft-ink hover:underline" onClick={() => setShowMonths(true)}>
            Different amount in some months
          </button>
        ))}
      <span className="flex flex-wrap items-center justify-between gap-2 pt-1">
        {row.kind !== "none" ? (
          <Button type="button" size="sm" variant="outline" className="text-ink-secondary hover:text-critical" onClick={removeBudget}>
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            Remove rule
          </Button>
        ) : (
          <span />
        )}
        <span className="flex gap-2">
          <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="submit" size="sm" disabled={saving || Boolean(capProblem)}>
            Save to draft
          </Button>
        </span>
      </span>
    </form>
  );
}
