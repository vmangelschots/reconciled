import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button } from "./ui/Button";
import { ChartTooltip } from "./ui/ChartTooltip";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "./ui/Table";
import { formatMoney, formatMoneyCompact, formatMoneyWhole } from "../lib/money";

const HEIGHT = 280;

const SERIES = [
  { key: "in_cents", name: "Money in", color: "var(--positive)" },
  { key: "out_cents", name: "Money out", color: "var(--chart-series-2)" },
];
// The part of money out that went into saving, as a lighter shade of the
// money-out bar - see specs/dashboard, "Saving in In vs out".
const SAVING = { key: "saving_cents", name: "into saving", color: "var(--chart-series-2)", opacity: 0.4 };

function hasSaving(months) {
  return months.some((m) => (m.saving_cents ?? 0) > 0);
}

// "2026-03" -> Date in local time (day 1), so labels never shift a month.
function monthDate(month) {
  const [year, m] = month.split("-").map(Number);
  return new Date(year, m - 1, 1);
}

function shortLabel(month) {
  return monthDate(month).toLocaleString(undefined, { month: "short" });
}

function longLabel(month) {
  return monthDate(month).toLocaleString(undefined, { month: "long", year: "numeric" });
}

export function InOutTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <ChartTooltip title={longLabel(row.month)}>
      {SERIES.map((s) => (
        <span key={s.key} className="flex items-center gap-2 text-ink-primary">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: s.color }} aria-hidden="true" />
          {s.name}: {formatMoney(row[s.key])}
        </span>
      ))}
      {row.saving_cents > 0 && (
        <span className="flex items-center gap-2 pl-4.5 text-xs text-ink-secondary">
          of which {formatMoneyWhole(row.saving_cents)} into saving
        </span>
      )}
      <strong className="text-ink-primary">Difference: {formatMoney(row.in_cents - row.out_cents)}</strong>
    </ChartTooltip>
  );
}

/**
 * Money in vs money out, one pair of bars per month (Recharts).
 * - months: [{ month: "YYYY-MM", in_cents, out_cents }], oldest first.
 * - width: optional fixed width. Without it the chart fills its parent
 *   via ResponsiveContainer; tests pass a width because jsdom has no
 *   layout for ResponsiveContainer to measure.
 */
export function InOutChart({ months: rows, width, showTable: controlledShowTable }) {
  const [ownShowTable, setShowTable] = useState(false);
  const saving = hasSaving(rows);
  // Money out is drawn as what was spent with what went into saving on top.
  const months = rows.map((m) => ({ ...m, spent_out_cents: m.out_cents - (m.saving_cents ?? 0) }));
  // A parent (a Panel header) can own the table toggle instead.
  const controlled = controlledShowTable !== undefined;
  const showTable = controlled ? controlledShowTable : ownShowTable;

  const chart = (
    <BarChart data={months} width={width} height={HEIGHT} barGap={2} barCategoryGap="24%">
      <CartesianGrid vertical={false} stroke="var(--chart-gridline)" />
      <XAxis
        dataKey="month"
        tickFormatter={shortLabel}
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
      <Tooltip content={<InOutTooltip />} cursor={{ fill: "var(--border)" }} isAnimationActive={false} />
      <Bar dataKey="in_cents" name="Money in" fill={SERIES[0].color} radius={[4, 4, 0, 0]} isAnimationActive={false} />
      {saving ? (
        [
          <Bar key="spent" dataKey="spent_out_cents" name="Money out" stackId="out" fill={SERIES[1].color} isAnimationActive={false} />,
          <Bar
            key="saving"
            dataKey={SAVING.key}
            name="Into saving"
            stackId="out"
            fill={SAVING.color}
            fillOpacity={SAVING.opacity}
            radius={[4, 4, 0, 0]}
            isAnimationActive={false}
          />,
        ]
      ) : (
        <Bar dataKey="out_cents" name="Money out" fill={SERIES[1].color} radius={[4, 4, 0, 0]} isAnimationActive={false} />
      )}
    </BarChart>
  );

  const totalIn = months.reduce((sum, m) => sum + m.in_cents, 0);
  const totalOut = months.reduce((sum, m) => sum + m.out_cents, 0);

  return (
    <div className="max-w-full">
      <ul className="mb-2 flex gap-4 text-sm text-ink-secondary" aria-label="Legend">
        {SERIES.map((s) => (
          <li key={s.key} className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: s.color }} aria-hidden="true" />
            {s.name}
          </li>
        ))}
        {saving && (
          <li className="flex items-center gap-1.5">
            <span
              className="h-2.5 w-2.5 rounded-sm"
              style={{ background: SAVING.color, opacity: SAVING.opacity }}
              aria-hidden="true"
            />
            {SAVING.name}
          </li>
        )}
      </ul>

      <div
        role="img"
        aria-label={`Money in vs money out over the last ${months.length} months: ${formatMoney(totalIn)} in, ${formatMoney(totalOut)} out`}
        className="rounded-lg bg-surface"
      >
        {width ? (
          chart
        ) : (
          <ResponsiveContainer width="100%" height={HEIGHT}>
            {chart}
          </ResponsiveContainer>
        )}
      </div>

      {!controlled && (
        <Button type="button" variant="outline" size="sm" className="mt-2" onClick={() => setShowTable((v) => !v)}>
          {showTable ? "Hide table" : "Show as table"}
        </Button>
      )}

      {showTable && (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Month</TableHead>
              <TableHead className="text-right">Money in</TableHead>
              <TableHead className="text-right">Money out</TableHead>
              {saving && <TableHead className="text-right">Into saving</TableHead>}
              <TableHead className="text-right">Difference</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {months.map((m) => (
              <TableRow key={m.month}>
                <TableCell>{longLabel(m.month)}</TableCell>
                <TableCell className="num text-right">{formatMoney(m.in_cents)}</TableCell>
                <TableCell className="num text-right">{formatMoney(m.out_cents)}</TableCell>
                {saving && <TableCell className="num text-right">{formatMoney(m.saving_cents ?? 0)}</TableCell>}
                <TableCell className="num text-right">{formatMoney(m.in_cents - m.out_cents)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
