import { AlertTriangle } from "lucide-react";
import { Link } from "react-router-dom";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { cn } from "../lib/cn";
import { formatMoney, formatMoneyCompact, formatMoneyWhole, formatSignedMoney } from "../lib/money";
import { monthLabel, monthName } from "../lib/months";
import { ChartTooltip } from "./ui/ChartTooltip";
import { Panel } from "./ui/Panel";

// The Liquidity view on Reports: is net worth growing, will there be enough
// buffer money, and does the plan fit the income - see specs/liquidity-report.

const HEIGHT = 220;
const whole = (cents) => formatMoneyWhole(cents);
const signedWhole = (cents) => formatMoneyWhole(cents, { signed: true });
const signed = (cents) => formatSignedMoney(cents);

const SOURCES = [
  { key: "liquid", label: "Liquid" },
  { key: "investments", label: "Investments" },
  { key: "property", label: "Property" },
  { key: "loans", label: "Loans" },
];

const FREE_SERIES = [
  { key: "earmarked_cents", name: "Planned", color: "var(--chart-series-2)" },
  { key: "free_cents", name: "Buffer money", color: "var(--positive)" },
];

// "Liquid +€300.00", or for a loan that came down "€450.97 principal paid".
function sourceText(key, cents) {
  if (key === "loans" && cents > 0) return `${formatMoney(cents)} principal paid`;
  return `${SOURCES.find((s) => s.key === key).label} ${signed(cents)}`;
}

function Legend({ series }) {
  return (
    <ul className="flex flex-wrap gap-4 text-sm text-ink-secondary" aria-label="Legend">
      {series.map((s) => (
        <li key={s.key} className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: s.color }} aria-hidden="true" />
          {s.name}
        </li>
      ))}
    </ul>
  );
}

/** Each month's net worth, its change and where the change came from. */
function NetWorthSection({ months, actions }) {
  const latest = [...months].reverse();
  return (
    <Panel title="Net worth" actions={actions} flush>
      {latest.length === 0 ? (
        <p className="px-5 pb-5 text-sm text-ink-muted">No balances in this period.</p>
      ) : (
        <ul className="flex flex-col divide-y divide-border border-t border-border" aria-label="Net worth per month">
          {latest.map((m) => {
            const parts = m.tiers ? SOURCES.filter((s) => m.tiers[s.key]) : [];
            return (
              <li key={m.month} className="flex flex-col gap-1 px-5 py-3" data-month={m.month}>
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-sm font-medium text-ink-primary">{monthLabel(m.month)}</span>
                  <span className="flex items-baseline gap-2">
                    {m.change_cents != null && m.change_cents !== 0 && (
                      <span className={cn("num text-xs", m.change_cents > 0 ? "text-positive" : "text-ink-secondary")}>
                        {signedWhole(m.change_cents)}
                      </span>
                    )}
                    <span className="num text-sm font-semibold text-ink-primary">{formatMoney(m.total_cents)}</span>
                  </span>
                </div>
                {(parts.length > 0 || m.saving_cents > 0) && (
                  <p className="num flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-ink-secondary">
                    {parts.map((s) => (
                      <span key={s.key}>{sourceText(s.key, m.tiers[s.key])}</span>
                    ))}
                    {m.saving_cents > 0 && (
                      <span className="text-ink-muted">{formatMoney(m.saving_cents)} into saving</span>
                    )}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

function FreeTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <ChartTooltip title={monthLabel(row.month)}>
      {[...FREE_SERIES].reverse().map((s) => (
        <span key={s.key} className="flex items-center gap-2 text-ink-primary">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: s.color }} aria-hidden="true" />
          {s.name}: {formatMoney(row[s.key])}
        </span>
      ))}
      {row.waiting_cents !== 0 && (
        <span className="text-xs text-ink-secondary">Waiting: {formatMoney(row.waiting_cents)}</span>
      )}
    </ChartTooltip>
  );
}

// "Buffer money +€100 since January": a rise in the positive colour, a fall
// in the secondary one, never critical.
function FreeTrend({ months }) {
  if (months.length < 2) return null;
  const first = months[0];
  const last = months[months.length - 1];
  const change = last.free_cents - first.free_cents;
  const since = first.month.slice(0, 4) === last.month.slice(0, 4) ? monthName(first.month) : monthLabel(first.month);
  return (
    <p className={cn("text-sm font-medium", change > 0 ? "text-positive" : "text-ink-secondary")}>
      Buffer money {signedWhole(change)} since {since}
    </p>
  );
}

function Reserves({ reserves }) {
  if (reserves.length === 0) return null;
  return (
    <div className="flex flex-col gap-1">
      <h3 className="text-xs font-medium tracking-wide text-ink-muted uppercase">Buffers</h3>
      <ul className="flex flex-col gap-1" aria-label="Buffers">
        {reserves.map((r) => (
          <li key={r.category_id} className="num text-sm text-ink-primary">
            {r.name} {whole(r.total_cents)} of {whole(r.goal_cents)}
            {r.below_cents > 0 && <span className="text-ink-secondary"> · {whole(r.below_cents)} below goal</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Planned and buffer money at each month end, its trend and the buffers. */
function FreeSection({ free, periodStart, width }) {
  const months = free.months;
  const beforeStart = periodStart < free.start_month;
  const startNote = beforeStart && (
    <p className="text-xs text-ink-muted">Envelopes start in {monthLabel(free.start_month)}.</p>
  );
  const latest = [...months].reverse();
  const chart = (
    <AreaChart data={months} width={width} height={HEIGHT}>
      <CartesianGrid vertical={false} stroke="var(--chart-gridline)" />
      <XAxis
        dataKey="month"
        tickFormatter={(m) => monthLabel(m, { short: true }).split(" ")[0]}
        tick={{ fill: "var(--ink-muted)", fontSize: 11 }}
        axisLine={{ stroke: "var(--chart-baseline)" }}
        tickLine={false}
      />
      <YAxis
        tickFormatter={formatMoneyCompact}
        tick={{ fill: "var(--ink-muted)", fontSize: 11 }}
        axisLine={false}
        tickLine={false}
        width={56}
      />
      <Tooltip content={<FreeTooltip />} isAnimationActive={false} />
      {FREE_SERIES.map((s) => (
        <Area
          key={s.key}
          type="monotone"
          dataKey={s.key}
          name={s.name}
          stroke={s.color}
          strokeWidth={2}
          fill={s.color}
          fillOpacity={0.12}
          isAnimationActive={false}
        />
      ))}
    </AreaChart>
  );
  return (
    <Panel title="Buffer money">
      <div className="flex flex-col gap-4">
        {months.length === 0 ? (
          startNote
        ) : (
          <>
            <FreeTrend months={months} />
            {startNote}
            {/* One month end is no trend: the table says it all. */}
            {months.length > 1 && (
              <>
                <Legend series={FREE_SERIES} />
                <div
                  role="img"
                  aria-label={`Buffer and planned money at each month end, ${months.length} months`}
                  className="max-w-full"
                >
                  {width ? chart : <ResponsiveContainer width="100%" height={HEIGHT}>{chart}</ResponsiveContainer>}
                </div>
              </>
            )}
            <table className="w-full text-sm" aria-label="Buffer money per month">
              <thead>
                <tr className="text-xs text-ink-muted">
                  <th className="py-1 text-left font-medium">Month end</th>
                  <th className="py-1 text-right font-medium">Planned</th>
                  <th className="py-1 text-right font-medium">Buffer money</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {latest.map((m) => (
                  <tr key={m.month}>
                    <td className="py-1.5 text-ink-primary">{monthLabel(m.month, { short: true })}</td>
                    <td className="num py-1.5 text-right text-ink-secondary">{formatMoney(m.earmarked_cents)}</td>
                    <td className="num py-1.5 text-right font-medium text-ink-primary">{formatMoney(m.free_cents)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
        <Reserves reserves={free.reserves} />
      </div>
    </Panel>
  );
}

/** The current year's plan against its income, and where buffer money heads. */
function PlanSection({ plan }) {
  const year = plan.year;
  const planLink = `/budgets?view=year&year=${year}`;
  return (
    <Panel
      title="This year's plan"
      actions={
        <Link to={planLink} className="text-accent hover:underline">
          Open the {year} plan
        </Link>
      }
    >
      <div className="flex flex-col gap-3">
        {plan.has_income ? (
          plan.heading_cents != null && (
            <p className={cn("text-sm font-medium", plan.heading_cents >= plan.free_cents ? "text-positive" : "text-ink-secondary")}>
              Buffer money heading to {whole(plan.heading_cents)} by December
            </p>
          )
        ) : (
          <p className="text-sm text-ink-secondary">
            <Link to={planLink} className="text-accent hover:underline">
              Add your income to the {year} plan to see if it fits
            </Link>
          </p>
        )}
        <table className="w-full text-sm" aria-label={`The ${year} plan per month`}>
          <thead>
            <tr className="text-xs text-ink-muted">
              <th className="py-1 text-left font-medium">Month</th>
              {plan.has_income && <th className="py-1 text-right font-medium">In</th>}
              <th className="py-1 text-right font-medium">Planned</th>
              {plan.has_income && <th className="py-1 text-right font-medium">Difference</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {plan.months.map((m) => {
              const over = plan.has_income && m.difference_cents < 0;
              return (
                <tr key={m.month} data-month={m.month} data-over={over || undefined} className={cn(over && "bg-warning/5")}>
                  <td className="py-1.5 text-ink-primary">
                    {monthName(m.month)}
                    {over && (
                      <span className="ml-1.5 inline-flex items-center gap-1 align-middle text-xs text-warning">
                        <AlertTriangle className="h-3.5 w-3.5" aria-label="More than comes in" />
                        <span className="hidden sm:inline">more than comes in</span>
                      </span>
                    )}
                  </td>
                  {plan.has_income && <td className="num py-1.5 text-right text-ink-secondary">{formatMoney(m.income_cents)}</td>}
                  <td className="num py-1.5 text-right text-ink-secondary">{formatMoney(m.fills_cents)}</td>
                  {plan.has_income && (
                    <td className={cn("num py-1.5 text-right font-medium", over ? "text-warning" : "text-ink-primary")}>
                      {signed(m.difference_cents)}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}

function NeedsEnvelopes() {
  return (
    <Panel>
      <p className="text-sm text-ink-secondary">
        <Link to="/budgets" className="text-accent hover:underline">
          Start envelopes to see your buffer money and plan
        </Link>
      </p>
    </Panel>
  );
}

/**
 * The three sections, stacked: Net worth and Buffer money follow the report's
 * period, This year's plan the current year. `actions` sits in the first
 * section's header (the view switch). `width` fixes the chart's width in
 * tests, where jsdom can't measure.
 */
export function LiquidityView({ data, actions, width }) {
  return (
    <div className="flex flex-col gap-4">
      <NetWorthSection months={data.net_worth} actions={actions} />
      {data.free ? <FreeSection free={data.free} periodStart={data.months[0]} width={width} /> : <NeedsEnvelopes />}
      {data.plan && <PlanSection plan={data.plan} />}
    </div>
  );
}
