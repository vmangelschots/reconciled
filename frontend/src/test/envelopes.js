// Builders for envelope responses (GET budgets/envelopes) in tests.

export function pot(id, name, kind, fields = {}) {
  const { rule = {}, ...rest } = fields;
  return {
    category_id: id,
    category_name: name,
    parent_id: null,
    kind,
    rule: {
      amount_cents: null,
      cap_cents: null,
      due_month: null,
      due_day: null,
      payments_cents: 0,
      full_year_cents: null,
      own_month: false,
      ...rule,
    },
    filled_cents: 0,
    spent_cents: 0,
    carry_cents: 0,
    available_cents: 0,
    proposal_cents: null,
    below_proposal: false,
    filled_this_year_cents: null,
    loan: false,
    spenders: [],
    ...rest,
  };
}

export function envelopes(pots, fields = {}) {
  const { headline = {}, attention = {}, ...rest } = fields;
  return {
    month: "2027-01",
    start_month: "2027-01",
    started: true,
    current: true,
    pots,
    no_pot: [],
    headline: {
      to_assign_cents: 0,
      shortfall_cents: 0,
      waiting_cents: 0,
      filled_cents: pots.reduce((s, p) => s + p.filled_cents, 0),
      spent_cents: pots.reduce((s, p) => s + p.spent_cents, 0),
      fill_all_cents: 0,
      verdict: { kind: "open", to_fill: 0, below_zero: 0 },
      ...headline,
    },
    attention: { shortfall: null, below_zero: [], by_date: [], bills: [], ...attention },
    ...rest,
  };
}
