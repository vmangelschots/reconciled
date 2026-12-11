import { useState } from "react";
import { useAccounts } from "../../accounts/AccountsContext";
import { updateCategory } from "../../api/categories";
import { formatMoney, parseCents } from "../../lib/money";
import { Button } from "../ui/Button";
import { Input } from "../ui/Input";
import { useToast } from "../ui/Toast";

// Accounts a reserve can count: outside the budget, and holding value rather
// than debt - see specs/envelopes, "A reserve's linked accounts".
const LINKABLE_TIERS = new Set(["investments", "property"]);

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

/**
 * A pot's Reserve and a category's Counts as saving - see
 * specs/budget-overview, "Marking a reserve in the budget sheet" and "Marking
 * a category as saving". A loan's payment category says its installments'
 * principal counts instead.
 */
export function PotSettings({ category, isPot, onSaved }) {
  const toast = useToast();
  const { accounts } = useAccounts();
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!category?.id || category.budget_kind === "income" || category.is_tab || category.is_tab_group) return null;

  const loans = category.loans ?? [];
  const linkable = accounts.filter((a) => LINKABLE_TIERS.has(a.tier) || (category.reserve_accounts ?? []).some((l) => l.id === a.id));

  async function save(data, message) {
    setBusy(true);
    try {
      await updateCategory(category.id, data);
      onSaved(category.id, false, message);
    } catch (e) {
      const errors = e.data ?? {};
      toast.error(errors.detail ?? Object.values(errors).flat()[0] ?? e.message);
    } finally {
      setBusy(false);
    }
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
              else if (category.is_reserve) save({ is_reserve: false }, `${category.name} is no longer a reserve.`);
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
    </section>
  );
}
