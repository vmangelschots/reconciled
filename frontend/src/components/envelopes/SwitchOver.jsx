import { useEffect, useState } from "react";
import { getBudgetSettings } from "../../api/budgets";
import { cn } from "../../lib/cn";
import { KIND_LABEL, money } from "../../lib/envelopes";
import { formatMoneyWhole as whole } from "../../lib/money";
import { currentMonth, monthLabel, shiftMonth } from "../../lib/months";
import { Button } from "../ui/Button";
import { MonthSwitcher } from "../ui/MonthSwitcher";
import { Panel } from "../ui/Panel";
import { PillSwitch } from "../ui/PillSwitch";

const FILL_KINDS = [
  { value: "top_up", label: "Top up to" },
  { value: "add_monthly", label: "Add each month" },
];

const SHOWN = 8;

function Step({ number, title, children }) {
  return (
    <section className="flex gap-3">
      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-surface-2 text-xs font-semibold text-ink-secondary">
        {number}
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <h3 className="text-sm font-semibold text-ink-primary">{title}</h3>
        {children}
      </div>
    </section>
  );
}

function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many}`;
}

/**
 * Starting envelopes - see openspec/specs/envelopes, "Switching over to
 * envelopes": the start month, Top up to or Add each month per monthly
 * budget, and what to know (To assign starts with all Everyday and Savings
 * money; subcategory budgets under a parent's are removed). Shown while
 * there is no start month. Categories that brought in more than they spent
 * are offered as Income, ticked - see "Income suggested at the switch-over".
 * onStart(startMonth, kinds, incomeIds) starts them.
 */
export function SwitchOver({ settings, categories, onStart }) {
  const now = currentMonth();
  const next = shiftMonth(now, 1);
  const [start, setStart] = useState(next);
  const [other, setOther] = useState(false);
  const [kinds, setKinds] = useState(() =>
    Object.fromEntries(settings.monthly.map((m) => [m.category_id, m.kind === "add_monthly" ? "add_monthly" : "top_up"])),
  );
  const [all, setAll] = useState(false);
  const [starting, setStarting] = useState(false);
  const [suggested, setSuggested] = useState(settings.income_suggestions ?? []);
  const [untickedIncome, setUntickedIncome] = useState(() => new Set());

  // The suggestions look back twelve months from the start month.
  useEffect(() => {
    if (start === next) return undefined;
    let live = true;
    getBudgetSettings(start)
      .then((s) => live && setSuggested(s.income_suggestions ?? []))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [start, next]);
  const shownSuggestions = start === next ? (settings.income_suggestions ?? []) : suggested;
  const monthly = settings.monthly;
  const shown = all ? monthly : monthly.slice(0, SHOWN);
  const others = ["yearly", "target", "bills"]
    .map((kind) => [kind, categories.filter((c) => c.budget_kind === kind).length])
    .filter(([, n]) => n > 0)
    .map(([kind, n]) => `${n} ${KIND_LABEL[kind].toLowerCase()}`);
  const allKind = Object.values(kinds).every((k) => k === "add_monthly") && monthly.length > 0 ? "add_monthly" : "top_up";

  async function start_() {
    setStarting(true);
    try {
      await onStart(
        start,
        kinds,
        shownSuggestions.map((s) => s.category_id).filter((id) => !untickedIncome.has(id)),
      );
    } finally {
      setStarting(false);
    }
  }

  const chip = (month) => (
    <button
      key={month}
      type="button"
      aria-pressed={start === month && !other}
      onClick={() => {
        setStart(month);
        setOther(false);
      }}
      className={cn(
        "rounded-full border px-3 py-1.5 text-sm",
        start === month && !other
          ? "border-accent bg-accent/10 font-medium text-ink-primary"
          : "border-border text-ink-secondary hover:bg-surface-2",
      )}
    >
      {monthLabel(month)}
    </button>
  );

  return (
    <Panel className="mx-auto w-full max-w-2xl">
      <div className="flex flex-col gap-6 p-1">
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-semibold text-ink-primary">Budgets are becoming envelopes</h2>
          <p className="text-sm text-ink-secondary">
            Each budget gets a pot. Money you put in a pot stays there until it&apos;s spent, month after month.
          </p>
        </div>

        <Step number={1} title="When do you start?">
          <div className="flex flex-wrap items-center gap-2">
            {chip(now)}
            {chip(next)}
            <button
              type="button"
              aria-pressed={other}
              onClick={() => setOther(true)}
              className={cn(
                "rounded-full border px-3 py-1.5 text-sm",
                other ? "border-accent bg-accent/10 font-medium text-ink-primary" : "border-border text-ink-secondary hover:bg-surface-2",
              )}
            >
              Other month…
            </button>
            {other && <MonthSwitcher month={start} onChange={setStart} short />}
          </div>
          <p className="text-xs text-ink-muted">
            {start <= now
              ? `Spending in ${monthLabel(start)} so far comes out of the pots you fill, so some may start below zero.`
              : `Pots start empty in ${monthLabel(start)}. Spending before then isn't in any pot.`}
          </p>
        </Step>

        <Step number={2} title="How should monthly budgets fill?">
          {monthly.length === 0 ? (
            <p className="text-sm text-ink-secondary">There are no monthly budgets to choose for.</p>
          ) : (
            <>
              <p className="text-xs text-ink-muted">
                Top up to: fill until the pot holds the amount. Add each month: add the amount, whatever is left.
              </p>
              <div className="flex items-center justify-end gap-2 text-xs text-ink-muted">
                Set all
                <PillSwitch
                  label="Set all"
                  options={FILL_KINDS}
                  value={allKind}
                  onChange={(kind) => setKinds(Object.fromEntries(monthly.map((m) => [m.category_id, kind])))}
                />
              </div>
              <ul className="flex flex-col divide-y divide-border">
                {shown.map((m) => (
                  <li key={m.category_id} className="flex flex-wrap items-center gap-x-3 gap-y-1.5 py-2">
                    <span className="min-w-0 flex-1 truncate text-sm text-ink-primary">{m.category_name}</span>
                    <span className="num text-sm text-ink-secondary">{m.amount_cents != null ? money(m.amount_cents) : "—"}</span>
                    <span className="w-full sm:w-auto">
                      <PillSwitch
                        label={`${m.category_name} fills`}
                        options={FILL_KINDS}
                        value={kinds[m.category_id]}
                        onChange={(kind) => setKinds((k) => ({ ...k, [m.category_id]: kind }))}
                      />
                    </span>
                  </li>
                ))}
              </ul>
              {!all && monthly.length > SHOWN && (
                <Button variant="ghost" size="sm" className="self-start text-accent" onClick={() => setAll(true)}>
                  … {monthly.length - SHOWN} more
                </Button>
              )}
            </>
          )}
          {others.length > 0 && <p className="text-xs text-ink-muted">Also coming along: {others.join(", ")}.</p>}
        </Step>

        <Step number={3} title="Which categories are income?">
          <p className="text-xs text-ink-muted">
            Every category becomes a pot. Money in an Income category goes to To assign instead.
          </p>
          {shownSuggestions.length === 0 ? (
            <p className="text-sm text-ink-secondary">
              No category brought in more than it spent. You can make one Income later.
            </p>
          ) : (
            <ul className="flex flex-col divide-y divide-border">
              {shownSuggestions.map((s) => (
                <li key={s.category_id} className="flex items-center gap-3 py-2">
                  <label className="flex min-w-0 flex-1 items-center gap-2 text-sm text-ink-primary">
                    <input
                      type="checkbox"
                      checked={!untickedIncome.has(s.category_id)}
                      onChange={() =>
                        setUntickedIncome((u) => {
                          const next_ = new Set(u);
                          if (next_.has(s.category_id)) next_.delete(s.category_id);
                          else next_.add(s.category_id);
                          return next_;
                        })
                      }
                    />
                    <span className="truncate">{s.parent_name ? `${s.parent_name} / ${s.category_name}` : s.category_name}</span>
                  </label>
                  <span className="num text-sm text-ink-secondary">{whole(s.in_cents)} in</span>
                </li>
              ))}
            </ul>
          )}
        </Step>

        <Step number={4} title="Good to know">
          <ul className="flex list-disc flex-col gap-1.5 pl-4 text-sm text-ink-secondary">
            <li>
              To assign starts with {settings.budget_money_cents != null ? whole(settings.budget_money_cents) : "all your money"}: all
              the money in Everyday and Savings. You fill your pots from it.
            </li>
            {settings.removed_caps.map((cap) => (
              <li key={cap.category_id}>
                {cap.name}&apos;s budget ({cap.held}) is removed and it spends from {cap.parent_name}.
              </li>
            ))}
            {settings.removed_caps.length === 0 && monthly.length + others.length > 0 && (
              <li>{plural(monthly.length, "monthly budget becomes a pot", "monthly budgets become pots")}, with their amounts.</li>
            )}
          </ul>
        </Step>

        <div className="flex justify-end">
          <Button onClick={start_} disabled={starting} className="w-full sm:w-auto">
            Start envelopes in {monthLabel(start)}
          </Button>
        </div>
      </div>
    </Panel>
  );
}
