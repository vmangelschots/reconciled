"""The month's envelopes. See openspec/specs/mcp-server, "A month's budget"."""

from budgets import utils
from budgets.month import month_budget
from reports.spending import month_spending
from budgets.models import Category

from .. import format as fmt
from ..registry import Arg, current_month, tool
from .reference import KIND_NAMES


def _condition(condition):
    if condition is None:
        return None
    condition = dict(condition)
    condition["buffer_id"] = condition.pop("reserve_id")
    condition["buffer_name"] = condition.pop("reserve_name")
    return condition


def _pot(row):
    """A pot with the names the app shows: `buffer` for a buffer's figures and
    the condition's buffer."""
    row = {**row, "kind": KIND_NAMES.get(row["kind"], row["kind"])}
    row["buffer"] = row.pop("reserve", None)
    if row.get("rule"):
        row["rule"] = {**row["rule"], "condition": _condition(row["rule"].get("condition"))}
    return row


def _headline(headline):
    headline = dict(headline)
    headline["buffer_money_cents"] = headline.pop("free_cents")
    headline["planned_money_cents"] = headline.pop("earmarked_cents")
    return headline


def _attention(attention):
    attention = dict(attention)
    attention["buffer_money_falling"] = attention.pop("free_falling", None)
    return attention


@tool(
    "get_budget",
    "Month budget",
    """
    A month's envelopes, with the same figures as the Budgets page. Every category is a pot, except Income
    categories and tabs. A pot has a rule (kind and its amounts, or "no rule"), the month's filled, spent and
    available (its balance at the month's end, which may be below zero), and the proposal Autofill would fill for the
    current month or a later one; a pot without a rule proposes what brings it back to zero. Subcategories of a
    parent that covers them spend from its pot (spenders), so their spending is already in its spent and is not
    counted again in the totals; a parent that groups its subcategories has `groups` true. Yearly and By date pots also give what was filled of the year's amount
    (filled_this_year_cents). Bills pots list each bill with its state. `headline` has To assign (money in the
    Everyday and Savings accounts plus open tabs that no pot holds; it may be below zero), the tabs' net
    (tabs_cents: owed to the household minus what it owes), the shortfall (To assign and every pot
    below zero together), money waiting for a category, buffer money (buffer_money_cents: the budget money minus
    what non-buffer pots hold above zero and what waits, so buffers count in it) and planned money
    (planned_money_cents: what the non-buffer pots hold above zero), the month's filled and spent across pots, and a
    verdict. A buffer is a pot kept aside, not to spend, whose goal is its rule's maximum (Save up to's maximum or
    Top up to's amount); it has `buffer` with its goal, total (its balance) and below, how far the total is under the
    goal; other pots have buffer null. A pot's rule may have a `condition`: while that buffer is below its goal, it
    fills `percent` of its amount (50 halves it, 0 pauses it); `holds` says whether the buffer was below its goal at
    the end of the month before, and then the condition's amount_cents (the rule's amount stays the full one) and
    the proposal are the reduced ones. `counts_as_saving` marks a
    category whose money out is saving, like pension.
    `income` lists the Income categories with what each brought into To assign this month. `attention` lists a lasting shortfall, buffer money
    falling, buffers making pots fill less this month (buffers_holding), pots below zero, By date pots still short
    of a date within 30 days, and missed bills. Before the start month the answer says
    envelopes haven't started and gives the month's spending per category instead.
    """,
    [Arg("month", "month", "The month, YYYY-MM. Defaults to the current month.")],
)
def get_budget(month=None):
    month = month or current_month()
    budget = month_budget(month, utils.today())
    if not budget["started"]:
        start = budget["start_month"]
        spent, uncategorized = month_spending(month)
        names = dict(Category.objects.filter(id__in=spent).values_list("id", "name"))
        return {
            "month": fmt.month(month),
            "started": False,
            "message": (
                f"Envelopes start in {start:%B %Y}." if start else "Envelopes haven't started: no start month is set."
            ),
            "start_month": fmt.month(start) if start else None,
            "spending": fmt.present(
                {
                    "categories": sorted(
                        ({"category_id": cid, "category_name": names.get(cid), "spent_cents": cents}
                         for cid, cents in spent.items()),
                        key=lambda r: -r["spent_cents"],
                    ),
                    "uncategorized_spent_cents": uncategorized,
                }
            ),
        }
    budget["pots"] = [_pot(r) for r in budget["pots"]]
    budget["headline"] = _headline(budget["headline"])
    budget["attention"] = _attention(budget["attention"])
    return fmt.present({**budget, "month": fmt.month(month), "start_month": fmt.month(budget["start_month"])})
