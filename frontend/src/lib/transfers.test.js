import { describe, expect, it } from "vitest";
import { transferTargets } from "./transfers";

const checking = { id: 1, name: "Checking", loan_paid_from: null };
const joint = { id: 2, name: "Joint", loan_paid_from: null };
const savings = { id: 3, name: "Savings", loan_paid_from: null };
const mortgage = { id: 4, name: "Mortgage", loan_paid_from: 1 };
const accounts = [checking, joint, savings, mortgage];
const names = (list) => list.map((a) => a.name);

describe("transferTargets", () => {
  it("leaves out the account itself and the loan it pays", () => {
    expect(names(transferTargets(accounts, [1]))).toEqual(["Joint", "Savings"]);
    expect(names(transferTargets(accounts, [2]))).toEqual(["Checking", "Savings", "Mortgage"]);
  });

  it("offers only the targets valid for every account of a group", () => {
    expect(names(transferTargets(accounts, [1, 2]))).toEqual(["Savings"]);
    expect(names(transferTargets(accounts, [2, 3]))).toEqual(["Checking", "Mortgage"]);
  });
});
