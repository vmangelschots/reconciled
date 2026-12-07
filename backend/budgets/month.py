"""A month's envelopes, as the Budgets page shows them and the MCP get_budget
tool returns them - one entry point so the two can't disagree. See
budgets/envelopes.py."""

from .envelopes import envelope_month


def month_budget(period_start, today):
    """Callers bring loan matches up to date first (sync_loans): loan bills
    are paid when their installment is matched."""
    return envelope_month(period_start, today)
