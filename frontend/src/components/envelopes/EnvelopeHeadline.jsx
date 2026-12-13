import { AlertTriangle, CalendarClock, Check, PiggyBank } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "../../lib/cn";
import { headlineHint, needsALook, toFill, verdictText } from "../../lib/envelopes";
import { formatMoneyWhole as whole } from "../../lib/money";
import { Button } from "../ui/Button";
import { Panel } from "../ui/Panel";
import { StatusBadge } from "../ui/StatusBadge";

function shortfallBreakdown(toAssignCents, pots) {
  return [
    toAssignCents < 0 && `To assign ${whole(toAssignCents)}`,
    ...pots.filter((p) => p.available_cents < 0).map((p) => `${p.label ?? p.category_name} ${whole(p.available_cents)}`),
  ]
    .filter(Boolean)
    .join(" · ");
}

/**
 * The month's headline - see specs/budget-overview, "Budget headline": To
 * assign (today's figure, labelled "Today" in another month), the
 * shortfall, the verdict, the month's Filled and Spent, what waits for a
 * category, Fill all from the current month on, and Needs a look.
 */
export function EnvelopeHeadline({ envelopes, pots, month, nowMonth, filling, onFillAll, onFocusToFill, onOpen }) {
  const { headline } = envelopes;
  const toAssign = headline.to_assign_cents;
  const past = month < nowMonth;
  const { cents: fillCents } = toFill(pots);
  const verdict = verdictText(headline, pots);
  const hint = headlineHint({ pots, month, startMonth: envelopes.start_month, toAssignCents: toAssign, nowMonth });
  const items = needsALook(envelopes.attention);
  const canJump = !past && toFill(pots).count > 0;

  return (
    <Panel flush>
      <div className="flex flex-col lg:flex-row">
        <div className="flex min-w-0 flex-1 flex-col gap-1.5 p-5" id="envelope-headline">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex flex-col gap-1">
              <div className="flex items-baseline gap-2">
                <span className="text-xs font-medium tracking-wide text-ink-muted uppercase">To assign</span>
                {month !== nowMonth && <span className="text-xs text-ink-muted">· Today</span>}
              </div>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span
                  data-testid="to-assign"
                  className={cn(
                    "num text-4xl font-semibold tracking-tight sm:text-5xl",
                    toAssign < 0 ? "text-critical" : "text-ink-primary",
                  )}
                >
                  {whole(toAssign)}
                </span>
                {headline.shortfall_cents > 0 && (
                  <span title={shortfallBreakdown(toAssign, pots)} data-testid="shortfall">
                    <StatusBadge tone="critical">{whole(headline.shortfall_cents)} short</StatusBadge>
                  </span>
                )}
              </div>
              <span className="sr-only">{`${whole(toAssign)} to assign`}</span>
            </div>
            {!past &&
              (fillCents > 0 ? (
                <Button onClick={onFillAll} disabled={filling} className="w-full sm:w-auto">
                  {filling ? "Filling…" : `Fill all · ${whole(fillCents)}`}
                </Button>
              ) : (
                pots.length > 0 && (
                  <span className="flex items-center gap-1 text-sm font-medium text-positive">
                    <Check className="h-4 w-4" aria-hidden="true" />
                    All filled
                  </span>
                )
              ))}
          </div>
          {canJump ? (
            <button
              type="button"
              onClick={onFocusToFill}
              className={cn("self-start text-sm font-medium hover:underline", verdict.critical ? "text-critical" : "text-ink-primary")}
            >
              {verdict.text}
            </button>
          ) : (
            <span className={cn("text-sm font-medium", verdict.critical ? "text-critical" : "text-ink-secondary")}>
              {verdict.text}
            </span>
          )}
          <span className="num text-sm text-ink-secondary">
            {whole(headline.filled_cents)} filled · {whole(headline.spent_cents)} spent
          </span>
          {headline.waiting_cents !== 0 && (
            <span className="text-sm text-ink-secondary">
              {whole(headline.waiting_cents)} waiting for a category ·{" "}
              <Link to="/review" className="text-accent hover:underline">
                Review →
              </Link>
            </span>
          )}
          {Boolean(headline.tabs_cents) && (
            <span className="text-sm text-ink-secondary" data-testid="on-tabs">
              Includes {whole(headline.tabs_cents)} on tabs ·{" "}
              <Link to="/" className="text-accent hover:underline">
                Open tabs →
              </Link>
            </span>
          )}
          {hint && <span className="text-xs text-ink-muted">{hint}</span>}
        </div>
        {items.length > 0 && (
          <div className="border-t border-border lg:w-80 lg:border-t-0 lg:border-l">
            <h2 className="px-5 pt-4 text-[15px] font-semibold text-ink-primary">Needs a look</h2>
            <ul className="flex flex-col py-2">
              {items.map((item) => (
                <li key={item.key}>
                  <button
                    type="button"
                    onClick={() =>
                      item.kind === "shortfall"
                        ? document.getElementById("envelope-headline")?.scrollIntoView?.({ behavior: "smooth" })
                        : onOpen(item.id)
                    }
                    className="flex min-h-11 w-full items-center gap-3 px-5 py-1.5 text-left hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none"
                  >
                    {item.kind === "buffer" ? (
                      <PiggyBank className="h-4 w-4 shrink-0 text-ink-secondary" aria-hidden="true" />
                    ) : item.upcoming ? (
                      <CalendarClock className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                    ) : (
                      <AlertTriangle
                        className={cn("h-4 w-4 shrink-0", item.critical ? "text-critical" : "text-warning")}
                        aria-hidden="true"
                      />
                    )}
                    <span className="flex min-w-0 flex-col">
                      <span className={cn("truncate text-sm", item.critical ? "text-critical" : "text-ink-primary")}>
                        {item.primary}
                      </span>
                      <span className="truncate text-xs text-ink-muted">{item.secondary}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </Panel>
  );
}
