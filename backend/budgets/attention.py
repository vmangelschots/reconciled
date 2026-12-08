"""Which budgets need attention in a month, shared by the overview and the
Budgets page so the two can't disagree - see openspec/specs/overview."""

from .models import Category


def attention_bills(rows):
    """Missed bills in the month, earliest first - see
    openspec/specs/bill-budgets. Bills due soon or not seen yet wait."""
    names = {row["category_id"]: row["category_name"] for row in rows}
    items = [
        {
            "category_id": row["category_id"],
            "category_name": row["category_name"],
            "parent_name": names.get(row["parent_id"]),
            "bill_id": bill["id"],
            "name": bill["name"],
            "due_date": bill["due_date"],
            "amount_cents": bill["amount_cents"],
        }
        for row in rows
        if row["kind"] == Category.BudgetKind.BILLS
        for bill in row["bills"]
        # A missed loan bill is the loan's own missed payment line.
        if bill["state"] == "missed" and bill["source"] != "loan"
    ]
    items.sort(key=lambda i: (i["due_date"], i["name"]))
    return items


