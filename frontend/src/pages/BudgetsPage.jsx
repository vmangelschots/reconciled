import { CalendarRange, Tags } from "lucide-react";
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  autofillPot,
  fillAll,
  getBudgetSettings,
  getEnvelopes,
  moveMoney,
  setBudgetStartMonth,
  setFill,
  setFills,
  switchOver,
} from "../api/budgets";
import { listCategories } from "../api/categories";
import { createPlan, listPlans } from "../api/plans";
import { BudgetSheet } from "../components/BudgetSheet";
import { EnvelopeHeadline } from "../components/envelopes/EnvelopeHeadline";
import { EnvelopeTable } from "../components/envelopes/EnvelopeTable";
import { MoveDialog } from "../components/envelopes/MoveDialog";
import { BeforeStart, StartMonthLine } from "../components/envelopes/StartMonth";
import { SwitchOver } from "../components/envelopes/SwitchOver";
import { Button, buttonVariants } from "../components/ui/Button";
import { EmptyState } from "../components/ui/EmptyState";
import { MonthSwitcher } from "../components/ui/MonthSwitcher";
import { PageHeader } from "../components/ui/PageHeader";
import { Panel } from "../components/ui/Panel";
import { PillSwitch } from "../components/ui/PillSwitch";
import { YearSwitcher } from "../components/ui/YearSwitcher";
import { YearPlanView } from "../components/YearPlanView";
import { useToast } from "../components/ui/Toast";
import { useMediaQuery } from "../hooks/useMediaQuery";
import { envelopeTable, money, withFills } from "../lib/envelopes";
import { formatMoneyWhole as whole } from "../lib/money";
import { currentMonth, isMonth, monthLabel, shiftMonth } from "../lib/months";

const VIEWS = [
  { value: "month", label: "Month" },
  { value: "year", label: "Year" },
];

// The Budgets page: the month view, or the year plans (?view=year&year=Y&plan=ID)
// - see specs/budget-overview, "Month and Year views".
export function BudgetsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [categories, setCategories] = useState(null);
  const view = searchParams.get("view") === "year" ? "year" : "month";

  useEffect(() => {
    listCategories().then(setCategories);
  }, []);

  if (view === "year") {
    return <YearPage searchParams={searchParams} setSearchParams={setSearchParams} categories={categories} setCategories={setCategories} />;
  }
  return <MonthPage searchParams={searchParams} setSearchParams={setSearchParams} categories={categories} setCategories={setCategories} />;
}

function ViewSwitch({ value, onChange }) {
  return <PillSwitch label="View" options={VIEWS} value={value} onChange={onChange} />;
}

function CategoriesButton() {
  return (
    <Link to="/categories" className={buttonVariants({ variant: "outline" })}>
      <Tags className="h-4 w-4" aria-hidden="true" />
      Categories
    </Link>
  );
}

function YearPage({ searchParams, setSearchParams, categories, setCategories }) {
  const thisYear = Number(currentMonth().slice(0, 4));
  const yearParam = Number(searchParams.get("year"));
  const year = Number.isInteger(yearParam) && yearParam >= 2000 && yearParam <= thisYear + 1 ? yearParam : thisYear;
  const planId = Number(searchParams.get("plan")) || null;
  const openCategory = Number(searchParams.get("category")) || null;
  const [bounds, setBounds] = useState({ first: null, last: thisYear + 1 });

  useEffect(() => {
    listPlans(year)
      .then((data) => setBounds({ first: data.first_year, last: data.last_year }))
      .catch(() => {});
  }, [year]);

  function go(params) {
    setSearchParams({ view: "year", ...params }, { replace: true });
  }

  // `month` leaves for the month view (after applying, or with nothing to plan).
  function changePlan(id, categoryId = null, month = null) {
    if (month) {
      setSearchParams({ month }, { replace: false });
      return;
    }
    go({ year: String(year), ...(id && { plan: String(id) }), ...(categoryId && { category: String(categoryId) }) });
  }

  return (
    <section className="flex flex-col gap-6">
      <PageHeader title="Budgets" actions={<CategoriesButton />}>
        <ViewSwitch
          value="year"
          onChange={(v) => v === "month" && setSearchParams({ month: year < thisYear ? `${year}-12` : currentMonth() })}
        />
        <YearSwitcher year={year} first={bounds.first} last={bounds.last} onChange={(y) => go({ year: String(y) })} />
      </PageHeader>
      <YearPlanView
        key={year}
        year={year}
        planId={planId}
        categories={categories ?? []}
        openCategory={openCategory}
        onPlanChange={changePlan}
        onCategoriesChanged={() => listCategories().then(setCategories)}
      />
    </section>
  );
}

function MonthPage({ searchParams, setSearchParams, categories, setCategories }) {
  // The month lives in the address (?month=YYYY-MM) so the overview can
  // link to a given month - see specs/budgets.
  const nowMonth = currentMonth();
  const month = isMonth(searchParams.get("month")) ? searchParams.get("month") : nowMonth;
  const setMonth = (m) => setSearchParams({ month: m }, { replace: true });
  // A category in the address opens its sheet, so the Forecast page can link
  // straight to a bill or budget.
  const linkedCategory = Number(searchParams.get("category")) || null;
  const [envelopes, setEnvelopes] = useState(null);
  const [settings, setSettings] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [highlight, setHighlight] = useState(() => new Set());
  const [pending, setPending] = useState(() => new Set());
  const [filling, setFilling] = useState(false);
  const [dialog, setDialog] = useState(null);
  const isWide = useMediaQuery("(min-width: 640px)");
  const toast = useToast();
  // Writes for the month run one after another, so fast typing can't land
  // out of order; only the latest write's headline is taken.
  const chain = useRef(Promise.resolve());
  const latest = useRef(0);
  const shown = useRef(month);
  shown.current = month;

  async function reload(forMonth = month) {
    try {
      const data = await getEnvelopes(forMonth);
      if (shown.current !== forMonth) return;
      setEnvelopes(data);
      if (!data.started && data.start_month == null) setSettings(await getBudgetSettings());
    } catch (e) {
      toast.error(e.message);
    }
  }

  useEffect(() => {
    setSelectedId(linkedCategory);
    setEnvelopes(null);
    reload(month);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [month]);

  // A server headline, when it belongs to the latest write.
  function takeHeadline(ticket, headline) {
    if (ticket !== latest.current || !headline) return;
    setEnvelopes((current) => current && { ...current, headline: { ...current.headline, ...headline } });
  }

  function enqueue(write) {
    latest.current += 1;
    const ticket = latest.current;
    const run = chain.current.then(write);
    chain.current = run.catch(() => {});
    return run.then((answer) => {
      takeHeadline(ticket, answer?.headline);
      return answer;
    });
  }

  function flash(ids) {
    setHighlight(new Set(ids));
  }

  function failed(e) {
    toast.error(e.data?.detail ?? (e.data ? Object.values(e.data).flat().join(" ") : e.message));
    reload();
  }

  function undoAction(message, fills, ids) {
    return {
      label: "Undo",
      onClick: async () => {
        try {
          await setFills(month, fills);
          toast.success(message);
          flash(ids);
          await reload();
        } catch (e) {
          failed(e);
        }
      },
    };
  }

  const pots = useMemo(() => envelopes?.pots ?? [], [envelopes]);
  const potsById = useMemo(() => Object.fromEntries(pots.map((p) => [p.category_id, p])), [pots]);
  const table = useMemo(() => (envelopes?.started ? envelopeTable(envelopes) : null), [envelopes]);
  const labels = useMemo(
    () => Object.fromEntries((table?.rows ?? []).filter((r) => r.type === "pot").map((r) => [r.pot.category_id, r.pot.label])),
    [table],
  );
  const labelled = pots.map((p) => ({ ...p, label: labels[p.category_id] ?? p.category_name }));

  function fill(pot, cents) {
    const id = pot.category_id;
    setEnvelopes((current) => withFills(current, { [id]: cents }));
    setPending((p) => new Set(p).add(id));
    enqueue(() => setFill(id, month, cents))
      .catch(failed)
      .finally(() =>
        setPending((p) => {
          const next = new Set(p);
          next.delete(id);
          return next;
        }),
      );
  }

  async function autofill(pot) {
    const before = potsById[pot.category_id]?.filled_cents ?? pot.filled_cents;
    try {
      const answer = await enqueue(() => autofillPot(pot.category_id, month));
      setEnvelopes((current) => withFills(current, { [pot.category_id]: answer.amount_cents }));
      flash([pot.category_id]);
      toast.success(`${pot.label} filled ${money(answer.amount_cents)}.`, {
        action: undoAction(`${pot.label} is back to ${money(before)}.`, [
          { category_id: pot.category_id, month, amount_cents: before },
        ], [pot.category_id]),
      });
    } catch (e) {
      failed(e);
    }
  }

  async function handleFillAll() {
    setFilling(true);
    const changes = Object.fromEntries(
      pots.filter((p) => p.below_proposal && p.proposal_cents != null).map((p) => [p.category_id, p.proposal_cents]),
    );
    setEnvelopes((current) => withFills(current, changes));
    try {
      const answer = await enqueue(() => fillAll(month));
      const count = answer.changed.length;
      const after = answer.headline?.to_assign_cents;
      flash(answer.changed.map((c) => c.category_id));
      await reload();
      toast.success(
        `Filled ${whole(answer.filled_cents)} across ${count} ${count === 1 ? "pot" : "pots"}.` +
          (after < 0 ? ` To assign is now ${whole(after)}.` : ""),
        {
          replace: "fill-all",
          action: undoAction(
            "Fill all undone.",
            answer.changed.map((c) => ({ category_id: c.category_id, month: c.month, amount_cents: c.before_cents })),
            answer.changed.map((c) => c.category_id),
          ),
        },
      );
    } catch (e) {
      failed(e);
    } finally {
      setFilling(false);
    }
  }

  async function handleMove({ from, to, amountCents, lowerYearly }) {
    const source = from != null ? potsById[from] : null;
    const destination = to != null ? potsById[to] : null;
    const name = (pot) => (pot ? (labels[pot.category_id] ?? pot.category_name) : "To assign");
    const previous = [source, destination]
      .filter(Boolean)
      .map((p) => ({ category_id: p.category_id, month, amount_cents: p.filled_cents }));
    try {
      // Covering from To assign raises the pot's fill; anything else is a Move.
      await enqueue(() =>
        from == null
          ? setFill(to, month, destination.filled_cents + amountCents)
          : moveMoney({ month, from, to, amountCents, lowerYearly }),
      );
      setDialog(null);
      flash(previous.map((p) => p.category_id));
      const fresh = await getEnvelopes(month);
      setEnvelopes(fresh);
      const moved = `Moved ${money(amountCents)} from ${name(source)} to ${name(destination)}.`;
      if (lowerYearly) {
        const rule = fresh.pots.find((p) => p.category_id === from)?.rule;
        const yearly = rule?.full_year_cents ?? rule?.amount_cents;
        toast.success(yearly != null ? `${moved} ${name(source)} is now ${money(yearly)} a year.` : moved);
      } else {
        toast.success(moved, { action: undoAction("Move undone.", previous, previous.map((p) => p.category_id)) });
      }
    } catch (e) {
      failed(e);
    }
  }

  async function handleBudgetSaved(id, _kindChanged, message, undo) {
    const action = undo && {
      label: "Undo",
      onClick: async () => {
        try {
          await undo.run();
          toast.success(undo.message);
          flash([id]);
          await reloadAll();
        } catch (e) {
          toast.error(e.data?.detail ?? e.message);
        }
      },
    };
    toast.success(message ?? "Pot updated.", { action });
    setSelectedId(null);
    flash([id]);
    await reloadAll();
  }

  async function reloadAll() {
    await listCategories().then(setCategories);
    await reload();
  }

  // Answers the fills that would go when moving the start later, false on
  // an error, else null.
  async function handleStartMonth(value, confirm = false) {
    try {
      await setBudgetStartMonth(value, confirm);
      toast.success(`Envelopes now start in ${monthLabel(value)}.`);
      await reload();
      return null;
    } catch (e) {
      if (e.data?.fills_removed) return e.data;
      toast.error(e.data?.detail ?? e.message);
      return false;
    }
  }

  async function handleSwitchOver(start, kinds, income) {
    try {
      await switchOver(start, kinds, income);
      toast.success(`Envelopes start in ${monthLabel(start)}.`);
      await listCategories().then(setCategories);
      if (start === month) await reload();
      else setMonth(start);
    } catch (e) {
      toast.error(e.data?.detail ?? (e.data ? Object.values(e.data).flat().join(" ") : e.message));
    }
  }

  function focusToFill() {
    const first = labelled.find((p) => p.below_proposal);
    document.querySelector(`[data-pot="${first?.category_id}"] input[data-fill-cell]`)?.focus();
  }

  const actions = {
    fill,
    autofill,
    move: (pot) => setDialog({ mode: "move", pot: { ...potsById[pot.category_id], label: pot.label } }),
    cover: (pot) => setDialog({ mode: "cover", pot: { ...potsById[pot.category_id], label: pot.label } }),
    open: setSelectedId,
    invalid: (text) => toast.error(`Couldn't read "${text}" as an amount.`),
  };

  const header = (
    <PageHeader title="Budgets" actions={<CategoriesButton />}>
      <ViewSwitch value="month" onChange={(v) => v === "year" && setSearchParams({ view: "year", year: month.slice(0, 4) })} />
      <MonthSwitcher month={month} onChange={setMonth} last={shiftMonth(nowMonth, 12)} />
    </PageHeader>
  );

  if (categories?.length === 0) {
    return (
      <section className="flex flex-col gap-6">
        {header}
        <Panel>
          <EmptyState
            action={
              <Link to="/categories" className={buttonVariants({ variant: "outline", size: "sm" })}>
                Add a category
              </Link>
            }
          >
            No categories yet.
          </EmptyState>
        </Panel>
      </section>
    );
  }

  function closeSheet() {
    setSelectedId(null);
    if (linkedCategory) setSearchParams({ month }, { replace: true });
  }

  let body;
  if (!envelopes || !categories) {
    body = <Panel loading />;
  } else if (!envelopes.started && envelopes.start_month == null) {
    body = settings ? <SwitchOver settings={settings} categories={categories} onStart={handleSwitchOver} /> : <Panel loading />;
  } else if (!envelopes.started) {
    body = (
      <Panel>
        <BeforeStart start={envelopes.start_month} onGo={setMonth} onSave={handleStartMonth} />
      </Panel>
    );
  } else {
    body = (
      <Fragment key={month}>
        <EnvelopeHeadline
          envelopes={envelopes}
          pots={labelled}
          month={month}
          nowMonth={nowMonth}
          filling={filling}
          onFillAll={handleFillAll}
          onFocusToFill={focusToFill}
          onOpen={setSelectedId}
        />
        {month === nowMonth && <PlanLinks month={month} />}
        <EnvelopeTable
          table={table}
          potsById={potsById}
          month={month}
          waitingCents={envelopes.headline.waiting_cents}
          pending={pending}
          highlight={highlight}
          actions={actions}
          footer={<StartMonthLine start={envelopes.start_month} onSave={handleStartMonth} />}
        />
        {dialog && (
          <MoveDialog
            mode={dialog.mode}
            pot={dialog.pot}
            pots={labelled}
            toAssignCents={envelopes.headline.to_assign_cents}
            month={month}
            onSubmit={handleMove}
            onClose={() => setDialog(null)}
          />
        )}
      </Fragment>
    );
  }

  return (
    <section className="flex flex-col gap-6">
      {header}
      {body}
      <BudgetSheet
        categoryId={envelopes?.started ? selectedId : null}
        envelopes={envelopes}
        table={table}
        categories={categories ?? []}
        month={month}
        wide={isWide}
        onAutofill={autofill}
        onSaved={handleBudgetSaved}
        onChanged={reloadAll}
        onClose={closeSheet}
        onOpen={setSelectedId}
      />
    </section>
  );
}

// "Plan the rest of the year" and, from 1 November, "Plan <next year>" or
// "Continue planning <next year> · <draft>" - see specs/budget-overview.
function PlanLinks({ month }) {
  const navigate = useNavigate();
  const toast = useToast();
  const year = Number(month.slice(0, 4));
  const monthNumber = Number(month.slice(5, 7));
  const nudge = monthNumber >= 11;
  const [next, setNext] = useState(null);

  useEffect(() => {
    if (!nudge) return;
    listPlans(year + 1)
      .then(setNext)
      .catch(() => {});
  }, [nudge, year]);

  async function restOfYear() {
    try {
      const plan = await createPlan({ year });
      navigate(`/budgets?view=year&year=${year}&plan=${plan.id}`);
    } catch (e) {
      toast.error(e.data?.detail ?? e.message);
    }
  }

  const latest = next?.drafts?.[0];
  const planned = next?.history?.length > 0;
  return (
    <div className="-mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 px-1 text-sm">
      {monthNumber < 12 && (
        <Button variant="ghost" size="sm" className="h-7 px-0 text-sm text-accent hover:bg-transparent hover:underline" onClick={restOfYear}>
          <CalendarRange className="h-4 w-4" aria-hidden="true" />
          Plan the rest of the year
        </Button>
      )}
      {nudge && next && !planned && (
        <Link
          to={latest ? `/budgets?view=year&year=${year + 1}&plan=${latest.id}` : `/budgets?view=year&year=${year + 1}`}
          className="text-sm font-medium text-accent hover:underline"
        >
          {latest ? `Continue planning ${year + 1} · ${latest.name}` : `Plan ${year + 1}`} →
        </Link>
      )}
    </div>
  );
}
