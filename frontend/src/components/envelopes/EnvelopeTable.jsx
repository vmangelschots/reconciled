import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/cn";
import {
  groupSums,
  money,
  potTransactionsLink,
  potLabels,
  transactionsLink,
} from "../../lib/envelopes";
import { formatMoney } from "../../lib/money";
import { monthName } from "../../lib/months";
import { Panel } from "../ui/Panel";
import { FillCell } from "./FillCell";
import { PotMenu } from "./PotMenu";
import { RowMenu } from "./RowMenu";

const HIGHLIGHT = "animate-[review-return_400ms_ease-out] bg-accent/5";

// Amounts in the table always show their cents, so the columns line up.
const cents = formatMoney;

// Name+caption, Filled, menu, Spent, Available on desktop; on a phone the
// name and Available on one line, then the caption, then Filled, Spent and
// the menu - see specs/budget-overview, "A phone-width screen".
const GRID =
  "grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 px-4 py-2 sm:grid-cols-[minmax(0,1fr)_8rem_2.5rem_6.5rem_6.5rem] sm:px-5";
// Rows without Filled keep their menu on the first line on a phone.
const GRID_ONE_LINE = cn(GRID, "grid-cols-[minmax(0,1fr)_auto_auto]");

// A row's name opens its transactions; on a phone, tapping the rest of the
// row (not a link, button or field) opens its sheet - see
// specs/budget-overview, "Budgets on a phone".
function phoneRowTap(onOpen) {
  return (e) => {
    if (window.matchMedia?.("(min-width: 640px)").matches) return;
    // React bubbles clicks from portals (menus, dialogs) through the row.
    if (!e.currentTarget.contains(e.target)) return;
    if (e.target.closest("a, button, input")) return;
    onOpen();
  };
}

const NAME = "flex min-w-0 flex-col text-left hover:underline";

// A small label beside a pot's name: "Buffer", "€3,200 below goal",
// "Halved" - see specs/budget-overview, "A buffer's row".
function PotLabel({ text, tone }) {
  return (
    <span
      className={cn(
        "shrink-0 rounded-full px-1.5 py-px text-[11px] leading-4 font-medium no-underline",
        tone === "neutral" ? "bg-accent/15 text-accent" : "bg-surface-2 text-ink-secondary",
      )}
    >
      {text}
    </span>
  );
}

function PotRow({ row, month, pending, highlight, actions }) {
  const pot = row.pot;
  const below = pot.available_cents < 0;
  const labels = potLabels(pot);
  const toFillCents = pot.proposal_cents != null ? Math.max(0, pot.proposal_cents - pot.filled_cents) : 0;
  return (
    <li
      className={cn(GRID, "group", highlight && HIGHLIGHT)}
      data-pot={pot.category_id}
      onClick={phoneRowTap(() => actions.open(pot.category_id))}
    >
      <Link to={potTransactionsLink(row, month)} className={cn(NAME, row.indent && "sm:pl-4")}>
        <span className="flex min-w-0 items-center gap-1.5">
          <span className={cn("truncate text-sm", row.indent ? "text-ink-primary" : "font-medium text-ink-primary")}>
            {pot.label}
          </span>
          {labels.map((label) => (
            <PotLabel key={label.text} {...label} />
          ))}
        </span>
        <span
          className={cn(
            "truncate text-xs",
            pot.kind === "bills" && pot.caption.endsWith(" over") ? "text-critical" : "text-ink-muted",
          )}
        >
          {pot.caption}
        </span>
      </Link>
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
            month={month}
            transactionsTo={potTransactionsLink(row, month)}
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

// A group lists the parent and all its subcategories.
function GroupRow({ row, potsById, month, onOpen }) {
  const sums = groupSums(row, potsById);
  const to = transactionsLink(row.id, month, { subcategories: true });
  return (
    <li className={cn(GRID_ONE_LINE, "group")} onClick={phoneRowTap(() => onOpen(row.id))}>
      <Link to={to} className={NAME}>
        <span className="truncate text-sm font-medium text-ink-primary">{row.name}</span>
      </Link>
      <span className={cn("num text-right text-sm sm:order-last", sums.available < 0 ? "text-critical" : "text-ink-secondary")}>
        {cents(sums.available)}
      </span>
      <span className="num hidden pr-2 text-right text-sm text-ink-secondary sm:block">{cents(sums.filled)}</span>
      <RowMenu label={row.name} month={month} transactionsTo={to} onOpen={() => onOpen(row.id)} />
      <span className="num hidden text-right text-sm text-ink-secondary sm:block">{cents(sums.spent)}</span>
    </li>
  );
}

// A subcategory spending from its parent's pot lists only itself.
function CoveredRow({ row, month, onOpen }) {
  const to = transactionsLink(row.id, month);
  return (
    <li className={cn(GRID_ONE_LINE, "group py-1.5")} onClick={phoneRowTap(() => onOpen(row.id))}>
      <Link to={to} className={cn(NAME, "sm:pl-4")}>
        <span className="truncate text-sm text-ink-secondary">{row.name}</span>
        <span className="text-xs text-ink-muted">From {row.parentName}</span>
      </Link>
      <span className="num text-right text-sm text-ink-secondary sm:col-start-4 sm:row-start-1">{cents(row.spentCents)}</span>
      <span className="sm:col-start-3 sm:row-start-1">
        <RowMenu label={row.name} month={month} transactionsTo={to} onOpen={() => onOpen(row.id)} />
      </span>
    </li>
  );
}

// An income category lists itself and any subcategories.
const incomeLink = (r, month) => transactionsLink(r.id, month, { subcategories: true });

// Income categories, collapsed at the end: what they brought into To assign.
function IncomeRows({ group, month, onOpen }) {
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
          <li key={r.id} className={cn(GRID_ONE_LINE, "group py-1.5")} onClick={phoneRowTap(() => onOpen(r.id))}>
            <Link to={incomeLink(r, month)} className={cn(NAME, "sm:pl-4")}>
              <span className="truncate text-sm text-ink-secondary">{r.name}</span>
              <span className="text-xs text-ink-muted">Into To assign</span>
            </Link>
            <span className="num text-right text-sm text-ink-secondary sm:col-start-5 sm:row-start-1">
              {cents(r.inCents)}
            </span>
            <span className="sm:col-start-3 sm:row-start-1">
              <RowMenu label={r.name} month={month} transactionsTo={incomeLink(r, month)} onOpen={() => onOpen(r.id)} />
            </span>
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
          if (row.type === "group") return <GroupRow key={row.key} row={row} potsById={potsById} month={month} onOpen={actions.open} />;
          if (row.type === "covered") return <CoveredRow key={row.key} row={row} month={month} onOpen={actions.open} />;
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
        {table.income.count > 0 && <IncomeRows group={table.income} month={month} onOpen={actions.open} />}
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
