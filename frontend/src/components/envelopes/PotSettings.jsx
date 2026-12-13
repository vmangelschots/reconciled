import { useState } from "react";
import { useAccounts } from "../../accounts/AccountsContext";
import { getReserveDependents, setCategoryCondition, updateCategory } from "../../api/categories";
import { formatMoney, parseCents } from "../../lib/money";
import { Button } from "../ui/Button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../ui/Dialog";
import { Input } from "../ui/Input";
import { useToast } from "../ui/Toast";

// Accounts a reserve can count: outside the budget, and holding value rather
// than debt - see specs/envelopes, "A reserve's linked accounts".
const LINKABLE_TIERS = new Set(["investments", "property"]);

// Rules that can fill less while a reserve is below its goal - see
// specs/fill-rules, "A condition on a reserve".
const CONDITION_KINDS = new Set(["top_up", "add_monthly", "save_up"]);

const selectClass =
  "h-8 min-w-28 flex-1 rounded-md border border-border bg-surface px-2 text-sm text-ink-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-accent";

// "Spending money and Hobbies", "A, B and C".
function names(list) {
  return list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list[list.length - 1]}`;
}

function Toggle({ label, text, checked, disabled, onChange }) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <input
        type="checkbox"
        className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--accent)]"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="flex flex-col gap-0.5">
        <span className="text-sm font-medium text-ink-primary">{label}</span>
        <span className="text-xs text-ink-secondary">{text}</span>
      </span>
    </label>
  );
}

function ReserveForm({ category, accounts, onSave, onCancel, busy }) {
  const [goal, setGoal] = useState(category.reserve_goal_cents != null ? (category.reserve_goal_cents / 100).toFixed(2) : "");
  const [linked, setLinked] = useState(() => new Set((category.reserve_accounts ?? []).map((a) => a.id)));
  const goalCents = parseCents(goal);
  const valid = Number.isFinite(goalCents) && goalCents > 0;

  function toggle(id) {
    setLinked((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <form
      className="flex flex-col gap-3 rounded-lg bg-surface-2 p-3"
      aria-label="Reserve"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) onSave(goalCents, [...linked]);
      }}
    >
      <label className="flex items-center gap-3 text-sm">
        <span className="w-12 shrink-0 text-ink-secondary">Goal</span>
        <Input
          inputMode="decimal"
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          placeholder="20000"
          aria-label="Goal"
          className="h-8 max-w-40"
          autoFocus
        />
      </label>
      <fieldset className="flex flex-col gap-1.5">
        <legend className="pb-1 text-xs text-ink-secondary">
          Accounts outside the budget that count toward it
        </legend>
        {accounts.length === 0 ? (
          <p className="text-xs text-ink-muted">No investment or property accounts to add.</p>
        ) : (
          accounts.map((account) => (
            <label key={account.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="h-4 w-4 accent-[var(--accent)]"
                checked={linked.has(account.id)}
                onChange={() => toggle(account.id)}
              />
              <span className="min-w-0 flex-1 truncate">{account.name}</span>
              <span className="num text-xs text-ink-muted">{formatMoney(account.current_balance_cents ?? 0)}</span>
            </label>
          ))
        )}
      </fieldset>
      <div className="flex justify-end gap-2">
        <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" size="sm" disabled={!valid || busy}>
          Save reserve
        </Button>
      </div>
    </form>
  );
}

function ConditionForm({ category, reserves, onSave, onCancel, busy }) {
  const current = category.condition;
  const [reserveId, setReserveId] = useState(String(current?.reserve_id ?? reserves[0]?.id ?? ""));
  const [percent, setPercent] = useState(String(current?.percent ?? 50));
  const value = Number(percent);
  const valid = reserveId !== "" && /^\d{1,2}$/.test(percent.trim()) && value >= 0 && value <= 99;
  return (
    <form
      className="flex flex-col gap-3 rounded-lg bg-surface-2 p-3"
      aria-label="Condition"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) onSave({ reserve_id: Number(reserveId), percent: value });
      }}
    >
      <div className="flex flex-wrap items-center gap-x-2 gap-y-2 text-sm text-ink-secondary">
        <span>Fill</span>
        <Input
          inputMode="numeric"
          value={percent}
          onChange={(e) => setPercent(e.target.value)}
          aria-label="Percentage"
          className="h-8 w-14 text-right"
          autoFocus
        />
        <span>% while</span>
        <select className={selectClass} value={reserveId} onChange={(e) => setReserveId(e.target.value)} aria-label="Reserve">
          {reserves.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
        <span>is below its goal</span>
      </div>
      <p className="text-xs text-ink-muted">
        Checked at the end of each month: from the next month on, Autofill and Fill all propose this share of the
        amount until the reserve is back at its goal. 0% pauses the pot.
      </p>
      <div className="flex justify-end gap-2">
        <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" size="sm" disabled={!valid || busy}>
          Save condition
        </Button>
      </div>
    </form>
  );
}

/**
 * A pot's Reserve and a category's Counts as saving - see
 * specs/budget-overview, "Marking a reserve in the budget sheet" and "Marking
 * a category as saving". A loan's payment category says its installments'
 * principal counts instead.
 */
export function PotSettings({ category, categories = [], isPot, onSaved }) {
  const toast = useToast();
  const { accounts } = useAccounts();
  const [editing, setEditing] = useState(false);
  const [editingCondition, setEditingCondition] = useState(false);
  const [unmarking, setUnmarking] = useState(null);
  const [busy, setBusy] = useState(false);
  if (!category?.id || category.budget_kind === "income" || category.is_tab || category.is_tab_group) return null;

  const loans = category.loans ?? [];
  const linkable = accounts.filter((a) => LINKABLE_TIERS.has(a.tier) || (category.reserve_accounts ?? []).some((l) => l.id === a.id));

  const reserves = categories.filter((c) => c.is_reserve && c.id !== category.id);
  const condition = category.condition;
  // A reserve with no other reserve to look at has nothing to offer here.
  const canCondition =
    isPot && CONDITION_KINDS.has(category.budget_kind) && !(category.is_reserve && reserves.length === 0 && !category.condition);

  async function run(request, message, after) {
    setBusy(true);
    try {
      await request();
      after?.();
      onSaved(category.id, false, message);
    } catch (e) {
      const errors = e.data ?? {};
      toast.error(errors.detail ?? Object.values(errors).flat()[0] ?? e.message);
    } finally {
      setBusy(false);
    }
  }

  function save(data, message) {
    return run(() => updateCategory(category.id, data), message);
  }

  function saveCondition(value, message) {
    return run(() => setCategoryCondition(category.id, category.budget_kind, value), message, () =>
      setEditingCondition(false),
    );
  }

  const unmark = () => save({ is_reserve: false }, `${category.name} is no longer a reserve.`);

  // Pots that fill less while this reserve is below its goal fill their full
  // amount again once it's unmarked: say so first - see specs/budget-overview,
  // "Unmarking a reserve that others depend on".
  async function askUnmark() {
    setBusy(true);
    let dependents = [];
    try {
      dependents = (await getReserveDependents(category.id)).dependents ?? [];
    } catch {
      dependents = [];
    } finally {
      setBusy(false);
    }
    if (dependents.length > 0) setUnmarking(dependents.map((d) => d.category_name));
    else unmark();
  }

  return (
    <section className="flex flex-col gap-4 border-b border-border px-5 py-4" aria-label="Pot settings">
      {isPot && (
        <div className="flex flex-col gap-3">
          <Toggle
            label="Reserve"
            text="A reserve's money counts as free money, like a household buffer. It has a goal, and accounts outside the budget can count toward it."
            checked={category.is_reserve || editing}
            disabled={busy}
            onChange={(on) => {
              if (on) setEditing(true);
              else if (category.is_reserve) askUnmark();
              else setEditing(false);
            }}
          />
          {category.is_reserve && !editing && (
            <p className="flex flex-wrap items-center gap-x-2 pl-7 text-xs text-ink-secondary">
              Goal {formatMoney(category.reserve_goal_cents ?? 0)}
              {(category.reserve_accounts ?? []).length > 0 &&
                ` · with ${category.reserve_accounts.map((a) => a.name).join(", ")}`}
              <Button type="button" size="sm" variant="ghost" className="h-7 px-2 text-accent" onClick={() => setEditing(true)}>
                Change
              </Button>
            </p>
          )}
          {editing && (
            <div className="pl-7">
              <ReserveForm
                category={category}
                accounts={linkable}
                busy={busy}
                onCancel={() => setEditing(false)}
                onSave={(goalCents, accountIds) =>
                  save(
                    { is_reserve: true, reserve_goal_cents: goalCents, reserve_account_ids: accountIds },
                    category.is_reserve ? `${category.name}'s reserve is updated.` : `${category.name} is a reserve now.`,
                  )
                }
              />
            </div>
          )}
        </div>
      )}
      {canCondition && (
        <div className="flex flex-col gap-3">
          <Toggle
            label="Fill less while a reserve is below its goal"
            text={
              reserves.length === 0
                ? "Mark a pot as a reserve to fill less while it's below its goal."
                : "Like halving spending money until the buffer is filled back up."
            }
            checked={condition != null || editingCondition}
            disabled={busy || (reserves.length === 0 && condition == null)}
            onChange={(on) => {
              if (on) setEditingCondition(true);
              else if (condition) saveCondition(null, `${category.name} fills its full amount again.`);
              else setEditingCondition(false);
            }}
          />
          {condition && !editingCondition && (
            <p className="flex flex-wrap items-center gap-x-2 pl-7 text-xs text-ink-secondary">
              {condition.percent}% while {condition.reserve_name} is below its goal
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="h-7 px-2 text-accent"
                onClick={() => setEditingCondition(true)}
              >
                Change
              </Button>
            </p>
          )}
          {editingCondition && reserves.length > 0 && (
            <div className="pl-7">
              <ConditionForm
                category={category}
                reserves={reserves}
                busy={busy}
                onCancel={() => setEditingCondition(false)}
                onSave={(value) => {
                  const reserve = reserves.find((r) => r.id === value.reserve_id);
                  saveCondition(
                    value,
                    `${category.name} fills ${value.percent}% while ${reserve?.name ?? "the reserve"} is below its goal.`,
                  );
                }}
              />
            </div>
          )}
        </div>
      )}
      {loans.length > 0 ? (
        <p className="text-xs text-ink-secondary">
          The principal of {loans.map((l) => l.name).join(" and ")}&apos;s installments counts as saving.
        </p>
      ) : (
        <Toggle
          label="Counts as saving"
          text="Money out here builds wealth rather than being spent, like pension contributions. Reports show it as saving."
          checked={category.counts_as_saving ?? false}
          disabled={busy}
          onChange={(on) =>
            save(
              { counts_as_saving: on },
              on ? `${category.name} counts as saving now.` : `${category.name} no longer counts as saving.`,
            )
          }
        />
      )}
      <Dialog open={unmarking != null} onOpenChange={(open) => !open && setUnmarking(null)}>
        <DialogContent className="max-w-[calc(100vw-2rem)] sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Unmark {category.name}?</DialogTitle>
            <DialogDescription>
              {names(unmarking ?? [])} will fill {(unmarking ?? []).length === 1 ? "its" : "their"} full amount again.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setUnmarking(null)}>
              Cancel
            </Button>
            <Button
              disabled={busy}
              onClick={() => {
                setUnmarking(null);
                unmark();
              }}
            >
              Unmark
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
