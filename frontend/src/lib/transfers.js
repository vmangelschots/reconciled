// The accounts a transaction (or a group of them) can be marked as a
// transfer with - see the account-transfers spec. `accounts` holds only
// active accounts. None of `accountIds` is a target, nor is a loan whose
// schedule one of them pays: the schedule already posts the principal. For
// several accounts that leaves the targets valid for every one of them.
export function transferTargets(accounts, accountIds) {
  const own = new Set(accountIds);
  return accounts.filter((a) => !own.has(a.id) && !own.has(a.loan_paid_from));
}
