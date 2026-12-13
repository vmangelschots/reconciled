"""The month's envelopes. See openspec/specs/mcp-server, "A month's budget"."""

from budgets import utils
from budgets.month import month_budget
from reports.spending import month_spending
from budgets.models import Category

from .. import format as fmt
from ..registry import Arg, current_month, tool
from .reference import KIND_NAMES


def _kind(row):
    return {**row, "kind": KIND_NAMES.get(row["kind"], row["kind"])}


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
    below zero together), money waiting for a category, free money (free_cents: the budget money minus what non-reserve
    pots hold above zero and what waits, so reserves count as free) and earmarked money (earmarked_cents: what the
    non-reserve pots hold above zero), the month's filled and spent across pots, and a verdict. A reserve pot has
    `reserve` with its goal, the off-budget accounts linked to it, its total (balance plus those accounts' values) and
    below_cents, how far that total is under the goal; other pots have reserve null. A pot's rule may have a
    `condition`: while that reserve is below its goal, it fills `percent` of its amount; `holds` says whether the
    reserve was below its goal at the end of the month before, and then the condition's amount_cents (the
    rule's amount stays the full one) and the proposal are the reduced ones. `counts_as_saving` marks a
    category whose money out is saving, like pension.
    `income` lists the Income categories with what each brought into To assign this month. `attention` lists a lasting shortfall, pots below zero, By
    date pots still short of a date within 30 days, and missed bills. Before the start month the answer says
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
    budget["pots"] = [_kind(r) for r in budget["pots"]]
    return fmt.present({**budget, "month": fmt.month(month), "start_month": fmt.month(budget["start_month"])})
