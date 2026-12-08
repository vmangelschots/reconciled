import { describe, expect, it } from "vitest";
import { amountText, parseAmount } from "./sums";

describe("parseAmount", () => {
  it.each([
    ["612", 61200],
    ["612.5", 61250],
    ["612,50", 61250],
    ["1.234,50", 123450],
    ["1,234.50", 123450],
    ["1.234", 123400],
    ["-50", -5000],
    ["", 0],
    ["  € 80 ", 8000],
  ])("reads %j", (text, cents) => expect(parseAmount(text)).toBe(cents));

  it("a sum", () => expect(parseAmount("600+12")).toBe(61200));
  it("dividing a year", () => expect(parseAmount("1200/12")).toBe(10000));
  it("rounds to cents", () => expect(parseAmount("100/3")).toBe(3333));
  it("follows precedence and parentheses", () => {
    expect(parseAmount("800-188")).toBe(61200);
    expect(parseAmount("2*(300+50)")).toBe(70000);
    expect(parseAmount("10+2*5")).toBe(2000);
    expect(parseAmount("12,5*2")).toBe(2500);
  });

  it.each(["600+", "abc", "1/0", "(5", "5)", "1.2.3", "12.34.5"])("rejects %j", (text) =>
    expect(parseAmount(text)).toBeNull(),
  );
});

describe("amountText", () => {
  it("shows whole euros without decimals", () => {
    expect(amountText(61200)).toBe("612");
    expect(amountText(61250)).toBe("612.50");
    expect(amountText(-5000)).toBe("-50");
  });
});
