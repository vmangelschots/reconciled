import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/cn";
import { groupSums, money, reserveCaption } from "../../lib/envelopes";
import { formatMoney } from "../../lib/money";
import { monthName } from "../../lib/months";
import { Panel } from "../ui/Panel";
import { FillCell } from "./FillCell";
import { PotMenu } from "./PotMenu";

const HIGHLIGHT = "animate-[review-return_400ms_ease-out] bg-accent/5";

// Amounts in the table always show their cents, so the columns line up.
const cents = formatMoney;

// Name+caption, Filled, menu, Spent, Available on desktop; on a phone the
// name and Available on one line, then the caption, then Filled, Spent and
// the menu - see specs/budget-overview, "A phone-width screen".
const GRID =
  "grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 px-4 py-2 sm:grid-cols-[minmax(0,1fr)_8rem_2.5rem_6.5rem_6.5rem] sm:px-5";

function PotRow({ row, month, pending, highlight, actions }) {
  const pot = row.pot;
  const below = pot.available_cents < 0;
  const reserve = reserveCaption(pot);
  const toFillCents = pot.proposal_cents != null ? Math.max(0, pot.proposal_cents - pot.filled_cents) : 0;
  return (
    <li className={cn(GRID, "group", highlight && HIGHLIGHT)} data-pot={pot.category_id}>
      <button
        type="button"
        onClick={() => actions.open(pot.category_id)}
        className={cn("flex min-w-0 flex-col text-left hover:underline", row.indent && "sm:pl-4")}
        aria-label={`Open ${pot.label}`}
      >
        <span className={cn("truncate text-sm", row.indent ? "text-ink-primary" : "font-medium text-ink-primary")}>
          {pot.label}
        </span>
        <span
          className={cn(
            "truncate text-xs",
            pot.kind === "bills" && pot.caption.endsWith(" over") ? "text-critical" : "text-ink-muted",
          )}
        >
          {pot.caption}
          {reserve && ` · ${reserve.text}`}
          {reserve?.below && <span className="text-ink-secondary"> · {reserve.below}</span>}
        </span>
      </button>
      <span
        className={cn(
          "num text-right text-sm font-semibold sm:order-last",
          below ? "text-critical" : "text-ink-primary",
        )}
        data-testid="available"
      >
        {cents(pot.available_cents)}
      </span>
      <span className="col-span-2 flex items-center gap-3 sm:contents">
        <span className="w-32 sm:w-auto">
          <FillCell
            cents={pot.filled_cents}
            label={pot.label}
            pending={pending}
            toFillCents={toFillCents}
            proposalLabel={`Proposal for ${monthName(month)}: ${money(pot.proposal_cents ?? 0)}`}
            onAutofill={
              pot.kind !== "manual" || toFillCents > 0 ? () => actions.autofill(pot) : undefined
            }
            onCommit={(cents) => actions.fill(pot, cents)}
            onInvalid={actions.invalid}
          />
        </span>
        <span className="sm:order-none">
          <PotMenu
            pot={pot}
            onAutofill={() => actions.autofill(pot)}
            onMove={() => actions.move(pot)}
            onCover={() => actions.cover(pot)}
            onOpen={() => actions.open(pot.category_id)}
          />
        </span>
        <span
          className={cn(
            "num ml-auto text-right text-sm sm:ml-0",
            pot.spent_cents === 0 ? "text-ink-muted" : "text-ink-primary",
          )}
          data-testid="spent"
        >
          <span className="sm:hidden">spent </span>
          {cents(pot.spent_cents)}
        </span>
      </span>
    </li>
  );
}

function GroupRow({ row, potsById, onOpen }) {
  const sums = groupSums(row, potsById);
  return (
    <li className={GRID}>
      <button
        type="button"
        onClick={() => onOpen(row.id)}
        className="flex min-w-0 flex-col text-left hover:underline"
        aria-label={`Open ${row.name}`}
      >
        <span className="truncate text-sm font-medium text-ink-primary">{row.name}</span>
      </button>
      <span className={cn("num text-right text-sm sm:order-last", sums.available < 0 ? "text-critical" : "text-ink-secondary")}>
        {cents(sums.available)}
      </span>
      <span className="hidden sm:contents">
        <span className="num pr-2 text-right text-sm text-ink-secondary">{cents(sums.filled)}</span>
        <span />
        <span className="num text-right text-sm text-ink-secondary">{cents(sums.spent)}</span>
      </span>
    </li>
  );
}

function CoveredRow({ row, onOpen }) {
  return (
    <li className={cn(GRID, "py-1.5")}>
      <button type="button" onClick={() => onOpen(row.id)} className="flex min-w-0 flex-col text-left hover:underline sm:pl-4">
        <span className="truncate text-sm text-ink-secondary">{row.name}</span>
        <span className="text-xs text-ink-muted">From {row.parentName}</span>
      </button>
      <span className="num text-right text-sm text-ink-secondary sm:col-start-4">{cents(row.spentCents)}</span>
    </li>
  );
}

// Income categories, collapsed at the end: what they brought into To assign.
function IncomeRows({ group, onOpen }) {
  const [open, setOpen] = useState(false);
  const Chevron = open ? ChevronDown : ChevronRight;
  return (
    <>
      <li>
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className="flex min-h-11 w-full items-center gap-2 px-4 py-2 text-left text-sm text-ink-secondary hover:bg-surface-2 sm:px-5"
        >
          <span>Income ({group.count})</span>
          <Chevron className="h-4 w-4" aria-hidden="true" />
          <span className="num ml-auto">{cents(group.inCents)} in</span>
        </button>
      </li>
      {open &&
        group.rows.map((r) => (
          <li key={r.id} className={cn(GRID, "py-1.5")}>
            <button
              type="button"
              onClick={() => onOpen(r.id)}
              className="flex min-w-0 flex-col text-left hover:underline sm:pl-4"
            >
              <span className="truncate text-sm text-ink-secondary">{r.name}</span>
              <span className="text-xs text-ink-muted">Into To assign</span>
            </button>
            <span className="num text-right text-sm text-ink-secondary sm:col-start-5">{cents(r.inCents)}</span>
          </li>
        ))}
    </>
  );
}

/**
 * The month's pots in category order - see openspec/specs/envelopes and
 * specs/budget-overview. Rows never re-sort while filling. `actions` holds
 * fill, autofill, move, cover, open and invalid.
 */
export function EnvelopeTable({ table, potsById, month, waitingCents, pending, highlight, actions, footer }) {
  return (
    <Panel flush className="overflow-hidden">
      <ul className="divide-y divide-border" data-envelope-table>
        <li
          className={cn(GRID, "hidden py-1.5 text-xs font-medium tracking-wide text-ink-muted uppercase sm:grid")}
          aria-hidden="true"
        >
          <span />
          <span className="pr-2 text-right">Filled</span>
          <span />
          <span className="text-right">Spent</span>
          <span className="text-right">Available</span>
        </li>
        {table.rows.map((row) => {
          if (row.type === "group") return <GroupRow key={row.key} row={row} potsById={potsById} onOpen={actions.open} />;
          if (row.type === "covered") return <CoveredRow key={row.key} row={row} onOpen={actions.open} />;
          const pot = potsById[row.pot.category_id];
          return (
            <PotRow
              key={row.key}
              row={{ ...row, pot: { ...pot, label: row.pot.label, caption: row.pot.caption } }}
              month={month}
              pending={pending.has(pot.category_id)}
              highlight={highlight.has(pot.category_id)}
              actions={actions}
            />
          );
        })}
        {table.income.count > 0 && <IncomeRows group={table.income} onOpen={actions.open} />}
        {waitingCents !== 0 && (
          <li className="flex min-h-11 items-center gap-3 px-4 py-2 text-sm sm:px-5">
            <span className="flex-1 text-ink-secondary">Uncategorized</span>
            <span className="num text-ink-secondary">{cents(waitingCents)} waiting</span>
            <Link to="/review" className="text-accent hover:underline">
              Review →
            </Link>
          </li>
        )}
        {footer}
      </ul>
    </Panel>
  );
}
