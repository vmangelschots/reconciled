import { describe, expect, it } from "vitest";
import { billLine, bufferNeedsMaximum, draftPayload, draftProblem, isChanged, startDraft, withBuffer, withKind } from "./budgetDraft";

const limits = (cents, cap = null) => ({
  default_cents: cents,
  cap_cents: cap,
  defaults: cents == null ? [] : [{ from_month: null, limit_cents: cents, cap_cents: cap }],
});

// A category's sheet in December 2026, and what an edit of it sends.
function sheet(category, source = {}, offersCondition = false) {
  const full = { id: 1, name: "Pot", ...category };
  const context = { category: full, month: "2026-12", offersCondition };
  const saved = startDraft({ category: full, ...source });
  return {
    saved,
    changed: (draft) => isChanged(draft, saved, context),
    problem: (draft) => draftProblem(draft, saved, context),
    send: (draft) => draftPayload(draft, saved, context),
  };
}

const topUp = (source) => sheet({ budget_kind: "top_up", monthly_limits: limits(40000) }, { amountCents: 40000, ...source });
const HALF = { reserveId: "9", share: "50", custom: "" };

describe("what counts as changed", () => {
  it("nothing at first", () => {
    const { saved, changed, send } = topUp();
    expect(changed(saved)).toBe(false);
    expect(send(saved)).toEqual({});
  });

  it("an amount changed back by hand", () => {
    const { saved, changed } = topUp();
    expect(changed({ ...saved, amount: "450" })).toBe(true);
    expect(changed({ ...saved, amount: "400.00" })).toBe(false);
    expect(changed({ ...saved, amount: "400,00" })).toBe(false);
  });

  it("a cleared or unreadable amount, also when it was 0 or none", () => {
    const zero = sheet({ budget_kind: "top_up" }, { amountCents: 0 });
    expect(zero.changed({ ...zero.saved, amount: "" })).toBe(true);
    const none = sheet({ budget_kind: "top_up" }, { amountCents: null });
    expect(none.changed(none.saved)).toBe(false);
    expect(none.changed({ ...none.saved, amount: "abc" })).toBe(true);
  });

  it("not a field the rule doesn't use", () => {
    const { saved, changed } = topUp();
    expect(changed({ ...saved, cap: "500", dueDay: "3" })).toBe(false);
  });

  it("not an empty bill line", () => {
    const { saved, changed } = sheet({ budget_kind: "bills" }, { bills: [{ id: 7, name: "Netflix", day: 5, amount_cents: 1799 }] });
    expect(changed({ ...saved, lines: [...saved.lines, billLine()] })).toBe(false);
    expect(changed({ ...saved, lines: [{ ...saved.lines[0], amount: "19.99" }] })).toBe(true);
    expect(changed({ ...saved, lines: [] })).toBe(true);
  });
});

describe("what is sent", () => {
  it("the default from the viewed month on", () => {
    const { saved, send } = topUp();
    expect(send({ ...saved, amount: "450" })).toEqual({ limit: { month: null, limit_cents: 45000, in_effect: "2026-12" } });
  });

  it("only for the month", () => {
    const { saved, send } = topUp();
    expect(send({ ...saved, amount: "450", thisMonthOnly: true })).toEqual({ limit: { month: "2026-12", limit_cents: 45000 } });
  });

  it("another monthly rule", () => {
    const { saved, send } = topUp();
    expect(send(withKind(saved, saved, "add_monthly"))).toEqual({ rule: { kind: "add_monthly", amount_cents: 40000 } });
    expect(send({ ...withKind(saved, saved, "save_up"), cap: "1600" })).toEqual({
      rule: { kind: "save_up", amount_cents: 40000, cap_cents: 160000 },
    });
  });

  it("a rule switch with the amount for this month only keeps the default", () => {
    const { saved, send } = topUp({ amountCents: 100000, ownMonth: true });
    expect(send({ ...withKind(saved, saved, "save_up"), cap: "1600", amount: "900" })).toEqual({
      rule: { kind: "save_up", amount_cents: 40000, cap_cents: 160000 },
      limit: { month: "2026-12", limit_cents: 90000 },
    });
  });

  it("Save up to's amount, its maximum, and a month's own amount", () => {
    const pot = { budget_kind: "save_up", monthly_limits: limits(50000, 1000000) };
    const { saved, send } = sheet(pot, { amountCents: 50000, capCents: 1000000 });
    expect(send({ ...saved, amount: "600" })).toEqual({ rule: { kind: "save_up", amount_cents: 60000, cap_cents: 1000000 } });
    expect(send({ ...saved, cap: "12000" })).toEqual({ rule: { kind: "save_up", amount_cents: 50000, cap_cents: 1200000 } });
    const own = sheet(pot, { amountCents: 70000, capCents: 1000000, ownMonth: true });
    expect(own.send({ ...own.saved, amount: "800" })).toEqual({ limit: { month: "2026-12", limit_cents: 80000 } });
  });

  it("yearly and by date", () => {
    const { saved, send } = sheet({ budget_kind: "yearly", yearly: { amount_cents: 120000, due: null } });
    expect(send({ ...saved, amount: "1300" })).toEqual({ rule: { kind: "yearly", amount_cents: 130000 } });
    expect(send({ ...withKind(saved, saved, "target"), dueDay: "1", dueMonth: "11" })).toEqual({
      rule: { kind: "target", amount_cents: 120000, due: "11-01" },
    });
    const date = sheet({ budget_kind: "target", yearly: { amount_cents: 120000, due: "11-01" } });
    expect(date.changed(date.saved)).toBe(false);
    expect(date.send({ ...date.saved, dueDay: "2" })).toEqual({ rule: { kind: "target", amount_cents: 120000, due: "11-02" } });
  });

  it("no rule and Income, which can't count as saving", () => {
    const { saved, send } = topUp();
    expect(send(withKind(saved, saved, "manual"))).toEqual({ rule: { kind: "manual" } });
    expect(send({ ...withKind(saved, saved, "income"), countsAsSaving: true })).toEqual({ rule: { kind: "income" } });
  });

  it("bills, with the switch to them", () => {
    const { saved, send } = topUp();
    const draft = withKind(saved, saved, "bills");
    const lines = [{ ...draft.lines[0], name: " Box ", day: "1", amount: "60" }, billLine()];
    expect(send({ ...draft, lines })).toEqual({
      rule: { kind: "bills" },
      month: "2026-12",
      bills: [{ name: "Box", day: 1, amount_cents: 6000 }],
    });
  });

  it("a condition alone, removed, or with the rule", () => {
    const { saved, send } = sheet({ budget_kind: "top_up", monthly_limits: limits(40000) }, { amountCents: 40000 }, true);
    expect(send({ ...saved, condition: HALF })).toEqual({ rule: { kind: "top_up", condition: { reserve_id: 9, percent: 50 } } });
    expect(send({ ...withKind(saved, saved, "add_monthly"), condition: { ...HALF, share: "custom", custom: "75" } })).toEqual({
      rule: { kind: "add_monthly", amount_cents: 40000, condition: { reserve_id: 9, percent: 75 } },
    });
    const halved = sheet({ budget_kind: "top_up", condition: { reserve_id: 9, percent: 50 } }, { amountCents: 40000 }, true);
    expect(halved.changed(halved.saved)).toBe(false);
    expect(halved.send({ ...halved.saved, condition: null })).toEqual({ rule: { kind: "top_up", condition: null } });
    expect(halved.send({ ...halved.saved, amount: "500" })).toEqual({
      limit: { month: null, limit_cents: 50000, in_effect: "2026-12" },
    });
  });

  it("the toggles with an amount", () => {
    const { saved, send } = topUp();
    expect(send({ ...saved, amount: "450", isReserve: true, countsAsSaving: true })).toEqual({
      limit: { month: null, limit_cents: 45000, in_effect: "2026-12" },
      is_reserve: true,
      counts_as_saving: true,
    });
  });
});

describe("what can't be saved", () => {
  it("an incomplete rule", () => {
    const { saved, problem } = topUp();
    expect(problem(saved)).toBeNull();
    expect(problem({ ...saved, amount: "" })).toBe("Give the rule an amount.");
    const saveUp = withKind(saved, saved, "save_up");
    expect(problem(saveUp)).toBe("Save up to needs a maximum.");
    expect(problem({ ...saveUp, cap: "100" })).toBe("The maximum can't be below €400.");
    expect(problem({ ...withKind(saved, saved, "target"), amount: "5" })).toBe("Pick the day and month it is due.");
    const bills = withKind(saved, saved, "bills");
    expect(problem({ ...bills, lines: [{ ...billLine(), name: "x" }] })).toBe("A bill's day is from 1 to 31.");
  });

  it("a percentage above 99", () => {
    const { saved, problem } = sheet({ budget_kind: "top_up" }, { amountCents: 1 }, true);
    expect(problem({ ...saved, condition: { ...HALF, share: "custom", custom: "100" } })).toBe("Give a percentage from 0 to 99.");
  });

  it("not because of an older rule without an amount, when only a toggle changed", () => {
    const { saved, problem } = sheet({ budget_kind: "add_monthly" }, { amountCents: null });
    expect(problem({ ...saved, countsAsSaving: true })).toBeNull();
  });
});

describe("Buffer", () => {
  it("switches a pot without a maximum, and back with the rule it had", () => {
    const { saved, changed } = topUp();
    const monthly = { ...withKind(saved, saved, "add_monthly"), amount: "450" };
    const on = withBuffer(monthly, saved, true);
    expect(on).toMatchObject({ kind: "save_up", amount: "450", isReserve: true });
    expect(withBuffer(on, saved, false)).toEqual(monthly);

    const gifts = sheet({ budget_kind: "manual" });
    const off = withBuffer({ ...withBuffer(gifts.saved, gifts.saved, true), cap: "5" }, gifts.saved, false);
    expect(gifts.changed(off)).toBe(false);
    expect(changed(withBuffer(saved, saved, true))).toBe(true);
  });

  it("keeps Counts as saving when turned off again", () => {
    const { saved } = sheet({ budget_kind: "manual" });
    const draft = { ...withBuffer(saved, saved, true), countsAsSaving: true };
    expect(withBuffer(draft, saved, false)).toMatchObject({ kind: "manual", countsAsSaving: true });
  });

  it("needs a maximum only while it is on in the draft", () => {
    const { saved, send } = sheet({ budget_kind: "save_up", is_reserve: true }, { amountCents: 50000, capCents: 1000000 });
    const draft = withKind(saved, saved, "add_monthly");
    expect(bufferNeedsMaximum(draft)).toBe(true);
    expect(bufferNeedsMaximum({ ...draft, isReserve: false })).toBe(false);
    expect(send({ ...draft, isReserve: false })).toEqual({ rule: { kind: "add_monthly", amount_cents: 50000 }, is_reserve: false });
  });
});
