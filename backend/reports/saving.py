"""How much of money out went into saving - see openspec/specs/dashboard, "The
saving share of money out", and the liquidity-report design, "Saving share".

Two parts per month: money out on categories that count as saving (pension),
through split parts like any money out; and the principal of loan
installments matched to a payment, which is the matched installment's value
adjustment: the loan's new value minus its value before. Interest is never
saving, and an unmatched payment has no principal yet.
"""

from django.db.models import Q, Sum
from django.db.models.functions import TruncMonth

from budgets.utils import month_range
from transactions.models import Transaction

from .spending import counted_transactions


def saving_by_month(start, end):
    """{first of month: cents into saving} for the months from `start` to
    `end`, inclusive; months without saving are left out."""
    stop = month_range(end)
    result = {}
    marked = Q(category__counts_as_saving=True) | Q(category__parent__counts_as_saving=True)
    rows = (
        counted_transactions(include_archived=True)
        .filter(marked, date__gte=start, date__lt=stop)
        .annotate(month=TruncMonth("date"))
        .values("month")
        .annotate(total=Sum("amount_cents"))
    )
    for row in rows:
        # Net of refunds, never below zero: a refund isn't negative saving.
        result[row["month"]] = max(0, -row["total"])
    principal = (
        Transaction.objects.filter(
            is_adjustment=True,
            loan_payment__isnull=False,
            loan_installment__gt=0,
            loan_payment__date__gte=start,
            loan_payment__date__lt=stop,
        )
        .annotate(month=TruncMonth("loan_payment__date"))
        .values("month")
        .annotate(total=Sum("amount_cents"))
    )
    for row in principal:
        if row["total"] > 0:
            result[row["month"]] = result.get(row["month"], 0) + row["total"]
    return {month: cents for month, cents in result.items() if cents}
