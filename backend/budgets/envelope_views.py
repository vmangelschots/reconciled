"""The envelope API - see the envelope-budgeting design, decision 8. Each
write returns the month's fresh headline, so the page updates To assign
without asking again."""

from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from transactions.loans import sync_loans

from . import utils
from .envelopes import envelope_month
from .month import month_budget
from .fills import FillError, autofill, fill_all, move, set_batch, set_fill
from .models import Category
from .utils import parse_month


def month_text(value):
    return value.isoformat()[:7] if value else None


def _month(value):
    month = parse_month(value)
    if month is None:
        raise ValueError("A month is required, as YYYY-MM.")
    return month


def _cents(value, name="amount_cents"):
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be a whole number of cents.")
    return value


def envelope_response(month, today=None):
    today = today or utils.today()
    result = month_budget(month, today)
    return {**result, "month": month_text(result["month"]), "start_month": month_text(result["start_month"])}


def headline(month):
    return envelope_month(month, utils.today()).get("headline")


class EnvelopesView(APIView):
    def get(self, request):
        try:
            month = _month(request.query_params.get("month"))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        today = utils.today()
        # Loan bills are paid when their installment is matched, so bring
        # the matches up to date first - see openspec/specs/loan-schedules.
        sync_loans(today)
        return Response(envelope_response(month, today))


class FillView(APIView):
    """PUT {amount_cents}: set a pot's fill for a month."""

    def put(self, request, category_id, month):
        category = get_object_or_404(Category, pk=category_id)
        try:
            month = _month(month)
            cents = _cents(request.data.get("amount_cents"))
            set_fill(category, month, cents)
        except (ValueError, FillError) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"amount_cents": cents, "headline": headline(month)})


class AutofillView(APIView):
    def post(self, request, category_id, month):
        category = get_object_or_404(Category, pk=category_id)
        try:
            month = _month(month)
            cents = autofill(category, month)
        except (ValueError, FillError) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"amount_cents": cents, "headline": headline(month)})


class FillBatchView(APIView):
    """PUT {month, fills: [{category_id, month, amount_cents}]}: set several
    fills at once - what Undo sends."""

    def put(self, request):
        try:
            month = _month(request.data.get("month"))
            lines = request.data.get("fills")
            if not isinstance(lines, list):
                raise ValueError("fills must be a list.")
            fills = []
            for line in lines:
                category = get_object_or_404(Category, pk=line.get("category_id"))
                fills.append((category, _month(line.get("month")), _cents(line.get("amount_cents"))))
            set_batch(fills)
        except (ValueError, FillError, AttributeError) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"headline": headline(month)})


class FillAllView(APIView):
    """POST {month}: raise every fill below its proposal to it."""

    def post(self, request):
        try:
            month = _month(request.data.get("month"))
            changed = fill_all(month)
        except (ValueError, FillError) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(
            {
                "changed": [{**c, "month": month_text(c["month"])} for c in changed],
                "filled_cents": sum(c["after_cents"] - c["before_cents"] for c in changed),
                "headline": headline(month),
            }
        )


class MoveView(APIView):
    """POST {month, from, to (null: To assign), amount_cents, lower_yearly}."""

    def post(self, request):
        data = request.data
        try:
            month = _month(data.get("month"))
            source = get_object_or_404(Category, pk=data.get("from"))
            destination = get_object_or_404(Category, pk=data["to"]) if data.get("to") is not None else None
            move(month, source, destination, _cents(data.get("amount_cents")), bool(data.get("lower_yearly")))
        except (ValueError, FillError) as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"headline": headline(month)})
