// Reads what was typed in an amount field as cents: a number in Belgian or
// English notation ("612", "612,50", "1.234,50", "1,234.50", "-50") or a
// sum of them with + - * / and parentheses ("600+12", "1200/12"). Blank is
// 0. Anything else is null. See openspec/specs/envelopes, "Sums in a
// Filled cell". A small parser of its own: never eval.

// One number: the last separator is the decimal mark when 1-2 digits
// follow it; any other separators group thousands.
function readNumber(text) {
  if (!/^[0-9.,]+$/.test(text) || !/[0-9]/.test(text)) return null;
  const last = Math.max(text.lastIndexOf(","), text.lastIndexOf("."));
  let whole = text;
  let fraction = "";
  if (last >= 0 && text.length - last - 1 <= 2 && text.length - last - 1 > 0) {
    whole = text.slice(0, last);
    fraction = text.slice(last + 1);
  } else if (last === text.length - 1) {
    return null;
  }
  const digits = whole.replace(/[.,]/g, "");
  if (whole !== "" && !/^[0-9]+$/.test(digits)) return null;
  // Grouping marks must group by three: "1.234" is fine, "12.34.5" isn't.
  if (/[.,]/.test(whole) && !/^[0-9]{1,3}([.,][0-9]{3})*$/.test(whole)) return null;
  return Number(`${digits || "0"}.${fraction || "0"}`);
}

function tokens(text) {
  const out = [];
  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (ch === " ") {
      i += 1;
    } else if ("+-*/()".includes(ch)) {
      out.push(ch);
      i += 1;
    } else if (/[0-9.,]/.test(ch)) {
      let j = i;
      while (j < text.length && /[0-9.,]/.test(text[j])) j += 1;
      const value = readNumber(text.slice(i, j));
      if (value == null) return null;
      out.push(value);
      i = j;
    } else {
      return null;
    }
  }
  return out;
}

// expression := term (("+" | "-") term)*; term := factor (("*" | "/") factor)*;
// factor := "-" factor | number | "(" expression ")"
function evaluate(list) {
  let at = 0;
  const peek = () => list[at];
  function factor() {
    const t = peek();
    if (t === "-") {
      at += 1;
      const v = factor();
      return v == null ? null : -v;
    }
    if (t === "+") {
      at += 1;
      return factor();
    }
    if (t === "(") {
      at += 1;
      const v = expression();
      if (v == null || peek() !== ")") return null;
      at += 1;
      return v;
    }
    if (typeof t === "number") {
      at += 1;
      return t;
    }
    return null;
  }
  function term() {
    let v = factor();
    while (v != null && (peek() === "*" || peek() === "/")) {
      const op = list[at];
      at += 1;
      const r = factor();
      if (r == null || (op === "/" && r === 0)) return null;
      v = op === "*" ? v * r : v / r;
    }
    return v;
  }
  function expression() {
    let v = term();
    while (v != null && (peek() === "+" || peek() === "-")) {
      const op = list[at];
      at += 1;
      const r = term();
      if (r == null) return null;
      v = op === "+" ? v + r : v - r;
    }
    return v;
  }
  const value = expression();
  return value == null || at !== list.length ? null : value;
}

export function parseAmount(text) {
  const trimmed = (text ?? "").replace(/€/g, "").trim();
  if (trimmed === "") return 0;
  const list = tokens(trimmed);
  if (!list || list.length === 0) return null;
  const value = evaluate(list);
  if (value == null || !Number.isFinite(value)) return null;
  return Math.round(value * 100);
}

// Cents as a cell shows them: "612", or "612.50" with cents.
export function amountText(cents) {
  if (cents == null) return "";
  return cents % 100 === 0 ? String(cents / 100) : (cents / 100).toFixed(2);
}
