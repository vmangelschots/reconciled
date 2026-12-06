from django.db import transaction
from django.db.models import Count, Sum
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from transactions.loans import sync_loans
from transactions.models import Transaction

from . import utils
from .bill_changes import apply_bills
from .defaults import set_default
from .loan_categories import active_loans, loan_categories
from .models import AMOUNT_KINDS, YEARLY_KINDS, Bill, BudgetSettings, Category, CategoryLimit, PotFill, YearlyBudget
from .envelopes import outflow_by_category, pot_of
from .summary import budgeted_categories, monthly_limits
from .serializers import CategorySerializer
from .month import month_budget
from .utils import parse_due, parse_month

POT_KINDS = set(Category.BudgetKind.values) - {Category.BudgetKind.NONE}


def pot_conflict(category):
    """Why `category` can't get a pot, or None: a top-level category and its
    subcategories don't both have one - see openspec/specs/envelopes, "A pot
    on a parent or on its subcategories"."""
    if category.parent is not None and category.parent.budget_kind != Category.BudgetKind.NONE:
        return f"{category.parent.name} holds the pot, and its subcategories spend from it."
    subs = [s.name for s in category.subcategories.exclude(budget_kind=Category.BudgetKind.NONE).order_by("name")]
    if subs:
        return f"Its subcategories {', '.join(subs)} hold pots. A category and its subcategories can't both have one."
    return None

# A loan's payment category takes its budget from the loans - see
# openspec/specs/bill-budgets.
LOAN_SET = "Its loans set this budget. Change it on the loan."


def loans_by_category():
    """{category id: [{account_id, name}]} for loans on active accounts."""
    result = {}
    for loan in active_loans().exclude(payment_category=None).select_related("account").order_by("account__name"):
        result.setdefault(loan.payment_category_id, []).append({"account_id": loan.account_id, "name": loan.account.name})
    return result


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer

    def get_queryset(self):
        return (
            Category.objects.select_related("parent")
            .prefetch_related("yearly_budgets", "limits", "bills")
            .annotate(transaction_count=Count("transactions"))
        )

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "loans": loans_by_category()}

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        subcategory_count = category.subcategories.count()
        if subcategory_count:
            return Response(
                {
                    "detail": (
                        f"{subcategory_count} subcategory/subcategories are still "
                        "nested under this category. Remove or re-parent them "
                        "before deleting it."
                    )
                },
                status=400,
            )
        transaction_count = category.transactions.count()
        if transaction_count:
            return Response(
                {
                    "detail": (
                        f"{transaction_count} transaction(s) are still assigned to this "
                        "category. Reassign them to another category or to "
                        "uncategorized before deleting it."
                    )
                },
                status=400,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["put"], url_path="limit")
    def set_limit(self, request, pk=None):
        """Set a specific month's override (month="YYYY-MM"), or with month
        omitted/null the default in effect in `in_effect` ("YYYY-MM",
        default: this month), from the month it started in until the next
        change - see openspec/specs/budgets."""
        category = self.get_object()
        if category.is_tab_group or category.is_tab:
            return Response({"detail": "Tabs aren't budgeted, so they take no limit."}, status=400)
        if category.id in loan_categories():
            return Response({"detail": LOAN_SET}, status=400)
        if category.budget_kind == Category.BudgetKind.NONE:
            # An amount on a category without a pot gives it Top up to - see
            # openspec/specs/budgets, "Set monthly limit per category".
            conflict = pot_conflict(category)
            if conflict:
                return Response({"detail": conflict}, status=400)
        elif category.budget_kind not in AMOUNT_KINDS:
            return Response(
                {"detail": "Only a Top up to, Add each month or Save up to pot takes a monthly amount."}, status=400
            )
        limit_cents = request.data.get("limit_cents")
        if limit_cents is None:
            return Response({"limit_cents": "This field is required."}, status=400)
        try:
            month = parse_month(request.data.get("month"))
        except ValueError as exc:
            return Response({"month": str(exc)}, status=400)
        try:
            in_effect = parse_month(request.data.get("in_effect")) or utils.today().replace(day=1)
        except ValueError as exc:
            return Response({"in_effect": str(exc)}, status=400)

        if category.budget_kind == Category.BudgetKind.NONE:
            category.budget_kind = Category.BudgetKind.TOP_UP
            category.save(update_fields=["budget_kind", "updated_at"])
        if month is None:
            limit = set_default(category, limit_cents, in_effect)
        else:
            limit, _created = CategoryLimit.objects.update_or_create(
                category=category, month=month, defaults={"limit_cents": limit_cents}
            )
        return Response(
            {
                "month": month.isoformat()[:7] if month else None,
                "limit_cents": limit.limit_cents,
            }
        )

    @set_limit.mapping.delete
    def remove_limit(self, request, pk=None):
        """Remove one month's override (?month=YYYY-MM), so that month uses
        the default limit again, or has none - see openspec/specs/budgets,
        "Remove a month's override"."""
        category = self.get_object()
        if category.is_tab_group or category.is_tab:
            return Response({"detail": "Tabs aren't budgeted, so they take no limit."}, status=400)
        if category.id in loan_categories():
            return Response({"detail": LOAN_SET}, status=400)
        try:
            month = parse_month(request.query_params.get("month"))
        except ValueError as exc:
            return Response({"month": str(exc)}, status=400)
        if month is None:
            return Response({"month": "Give the month whose override to remove."}, status=400)
        deleted, _ = category.limits.filter(month=month).delete()
        if not deleted:
            return Response({"detail": "This category has no override for that month."}, status=404)
        return self._category_response(category)

    @action(detail=True, methods=["put"], url_path="budget")
    def set_budget(self, request, pk=None):
        """Give a category a pot or switch its fill rule: {kind, amount_cents,
        cap_cents (Save up to's maximum), due: "MM-DD"}. A rule switch keeps
        the pot's fills; between Top up to, Add each month and Save up to the
        amounts stay, between the yearly kinds the amount and history stay,
        otherwise the old rule's amounts go. A yearly amount applies from the
        current year on. Bills takes no amount: its bills are set with PUT
        .../bills/. See openspec/specs/budgets and fill-rules."""
        category = self.get_object()
        if category.is_tab_group or category.is_tab:
            return Response({"detail": "Tabs aren't budgeted, so they take no budget."}, status=400)
        if category.id in loan_categories():
            return Response({"detail": LOAN_SET}, status=400)
        kind = request.data.get("kind")
        if kind not in POT_KINDS:
            return Response({"kind": "Must be one of: " + ", ".join(sorted(POT_KINDS)) + "."}, status=400)
        if category.budget_kind == Category.BudgetKind.NONE:
            conflict = pot_conflict(category)
            if conflict:
                return Response({"detail": conflict}, status=400)
        amount_cents = request.data.get("amount_cents")
        if amount_cents is not None and (not isinstance(amount_cents, int) or amount_cents < 0):
            return Response({"amount_cents": "Must be a whole number of cents, 0 or more."}, status=400)
        cap_cents = request.data.get("cap_cents")
        if kind == Category.BudgetKind.SAVE_UP:
            if amount_cents is None:
                return Response({"amount_cents": "Save up to needs an amount a month."}, status=400)
            if not isinstance(cap_cents, int) or isinstance(cap_cents, bool):
                return Response({"cap_cents": "Save up to needs a maximum."}, status=400)
            if cap_cents < amount_cents:
                return Response({"cap_cents": "The maximum can't be below the amount a month."}, status=400)
        due = (None, None)
        if kind in YEARLY_KINDS and amount_cents is None:
            return Response({"amount_cents": "A yearly budget needs an amount."}, status=400)
        if kind == Category.BudgetKind.TARGET:
            if not request.data.get("due"):
                return Response({"due": "A yearly budget on a date needs a due date."}, status=400)
            try:
                due = parse_due(request.data["due"])
            except ValueError as exc:
                return Response({"due": str(exc)}, status=400)

        with transaction.atomic():
            # Bills belong to the Bills kind only; any other kind's amounts
            # go when switching to Bills - see openspec/specs/bill-budgets.
            if kind != Category.BudgetKind.BILLS:
                category.bills.all().delete()
            if kind in (Category.BudgetKind.BILLS, Category.BudgetKind.MANUAL):
                category.limits.all().delete()
                category.yearly_budgets.all().delete()
            elif kind in AMOUNT_KINDS:
                # Between Top up to, Add each month and Save up to the
                # amounts stay - see openspec/specs/budgets.
                category.yearly_budgets.all().delete()
                if kind != Category.BudgetKind.SAVE_UP:
                    category.limits.filter(month__isnull=True).update(cap_cents=None)
                if amount_cents is not None:
                    set_default(
                        category, amount_cents, utils.today().replace(day=1),
                        cap_cents if kind == Category.BudgetKind.SAVE_UP else None,
                    )
            else:
                if category.budget_kind not in YEARLY_KINDS:
                    category.limits.all().delete()
                YearlyBudget.objects.update_or_create(
                    category=category,
                    from_year=utils.today().year,
                    defaults={"amount_cents": amount_cents, "due_month": due[0], "due_day": due[1]},
                )
            category.budget_kind = kind
            category.save(update_fields=["budget_kind", "updated_at"])

        return self._category_response(category)

    @set_budget.mapping.delete
    def remove_budget(self, request, pk=None):
        """Remove a category's pot, whatever its rule: its amounts, yearly
        amounts and history, and bills go, and it has no pot - see
        openspec/specs/budgets, "Remove a category's budget"."""
        category = self.get_object()
        if category.is_tab_group or category.is_tab:
            return Response({"detail": "Tabs aren't budgeted, so they have no budget to remove."}, status=400)
        if category.id in loan_categories():
            return Response({"detail": LOAN_SET}, status=400)
        with transaction.atomic():
            category.limits.all().delete()
            category.yearly_budgets.all().delete()
            category.bills.all().delete()
            # Its balance goes back to To assign by itself: To assign is
            # what no pot holds.
            category.fills.all().delete()
            category.budget_kind = Category.BudgetKind.NONE
            category.save(update_fields=["budget_kind", "updated_at"])
        return self._category_response(category)

    @set_budget.mapping.get
    def removal(self, request, pk=None):
        """What removing the pot takes away, for the dialog that asks first:
        {fill_count, override_count, balance_cents} - the balance goes back
        to To assign, below zero it comes out of it. See "Removing a budget
        asks first"."""
        category = self.get_object()
        start = BudgetSettings.load().start_month
        balance = 0
        if start is not None and category.budget_kind != Category.BudgetKind.NONE:
            categories = list(budgeted_categories())
            mapping = pot_of(categories)
            balance = (category.fills.filter(month__gte=start).aggregate(total=Sum("amount_cents"))["total"] or 0) - sum(
                cents for cid, cents in outflow_by_category(start).items() if mapping.get(cid) == category.id
            )
        return Response(
            {
                "fill_count": category.fills.count(),
                "override_count": category.limits.filter(month__isnull=False).count(),
                "balance_cents": balance,
            }
        )

    def _category_response(self, category):
        return Response(CategorySerializer(self.get_queryset().get(pk=category.pk), context=self.get_serializer_context()).data)

    @action(detail=True, methods=["put"], url_path="bills")
    def set_bills(self, request, pk=None):
        """Set a Bills category's bills from a month on: {month: "YYYY-MM"
        (the viewed month, default the current one), bills: [{id?, name,
        day, amount_cents}]}. Lines with an id are the bills counting in
        that month; earlier months keep what they had - see
        openspec/specs/bill-budgets."""
        category = self.get_object()
        if category.id in loan_categories():
            return Response({"detail": LOAN_SET}, status=400)
        if category.budget_kind != Category.BudgetKind.BILLS:
            return Response({"detail": "Only a Bills category takes bills."}, status=400)
        try:
            month = parse_month(request.data.get("month")) or utils.today().replace(day=1)
        except ValueError as exc:
            return Response({"month": str(exc)}, status=400)
        lines = request.data.get("bills")
        if not isinstance(lines, list):
            return Response({"bills": "Must be a list of bills."}, status=400)
        errors, cleaned = self._clean_bills(category, month, lines)
        if errors:
            return Response({"bills": errors}, status=400)
        with transaction.atomic():
            apply_bills(category, month, cleaned)
        return Response(
            CategorySerializer(self.get_queryset().get(pk=category.pk), context=self.get_serializer_context()).data
        )

    @action(detail=True, methods=["post"], url_path="bills/from-payment")
    def bill_from_payment(self, request, pk=None):
        """Make a payment that pays no bill a bill: {transaction, name}. It
        is due on the payment's day for its amount, from its month on - see
        openspec/specs/bill-budgets, "Add a payment as a bill"."""
        category = self.get_object()
        if category.id in loan_categories():
            return Response({"detail": LOAN_SET}, status=400)
        if category.budget_kind != Category.BudgetKind.BILLS:
            return Response({"detail": "Only a Bills category takes bills."}, status=400)
        name = str(request.data.get("name") or "").strip()
        if not name:
            return Response({"name": "A bill needs a name."}, status=400)
        covered = [category.id, *category.subcategories.values_list("id", flat=True)]
        payment = Transaction.objects.filter(
            id=request.data.get("transaction"), category_id__in=covered, amount_cents__lt=0
        ).first()
        if payment is None:
            return Response({"transaction": "Not a payment in this category."}, status=400)
        Bill.objects.create(
            category=category,
            name=name,
            day=payment.date.day,
            amount_cents=-payment.amount_cents,
            from_month=payment.date.replace(day=1),
        )
        return Response(
            CategorySerializer(self.get_queryset().get(pk=category.pk), context=self.get_serializer_context()).data
        )

    @staticmethod
    def _clean_bills(category, month, lines):
        existing = {b.id for b in category.bills.all() if b.counts_in(month)}
        errors, cleaned = [], []
        for line in lines:
            line = line if isinstance(line, dict) else {}
            error = {}
            name = str(line.get("name") or "").strip()
            day, amount, bill_id = line.get("day"), line.get("amount_cents"), line.get("id")
            if not name:
                error["name"] = "A bill needs a name."
            if not isinstance(day, int) or isinstance(day, bool) or not 1 <= day <= 31:
                error["day"] = "Must be a day from 1 to 31."
            if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
                error["amount_cents"] = "Must be a whole number of cents above 0."
            if bill_id is not None and bill_id not in existing:
                error["id"] = "Not a bill of this category."
            errors.append(error)
            cleaned.append({"id": bill_id, "name": name, "day": day, "amount_cents": amount})
        return ([e for e in errors] if any(errors) else []), cleaned


class BudgetSummaryView(APIView):
    def get(self, request):
        month_param = request.query_params.get("month")
        if not month_param:
            return Response({"detail": "month query param (YYYY-MM) is required."}, status=400)
        try:
            period_start = parse_month(month_param)
            if period_start is None:
                raise ValueError(month_param)
        except ValueError:
            return Response({"detail": "month must be in YYYY-MM format."}, status=400)
        today = utils.today()
        # Loan bills are paid when their installment is matched, so bring
        # the matches up to date first - see openspec/specs/loan-schedules.
        sync_loans(today)
        return Response({"month": month_param, **month_budget(period_start, today)})


def _format_month(value):
    return value.isoformat()[:7] if value else None


class BudgetSettingsView(APIView):
    """The envelopes' start month - see openspec/specs/envelopes, "The start
    month". GET: {start_month, removed_caps, monthly}, `monthly` being the
    budgets the switch-over asks about. PUT {start_month, confirm}: moves it.
    It can't be cleared, and moving it later answers 409 with the fills it
    would remove until `confirm` is true."""

    def get(self, request):
        return Response(settings_response(BudgetSettings.load()))

    def put(self, request):
        settings = BudgetSettings.load()
        try:
            start_month = parse_month(request.data.get("start_month"))
        except ValueError as exc:
            return Response({"start_month": str(exc)}, status=400)
        if settings.start_month is None:
            return Response({"detail": "Switch over to envelopes first."}, status=400)
        if start_month is None:
            return Response({"start_month": "Envelopes need a start month; it can be moved, not cleared."}, status=400)
        removed = PotFill.objects.filter(month__lt=start_month).select_related("category").order_by("month", "category__name")
        if removed and not request.data.get("confirm"):
            return Response(
                {
                    "detail": f"Fills before {start_month:%B %Y} will be removed.",
                    "fills_removed": [
                        {
                            "category_id": f.category_id,
                            "category_name": f.category.name,
                            "month": _format_month(f.month),
                            "amount_cents": f.amount_cents,
                        }
                        for f in removed
                    ],
                },
                status=409,
            )
        with transaction.atomic():
            removed.delete()
            settings.start_month = start_month
            settings.save()
        return Response(settings_response(settings))


SWITCH_KINDS = {Category.BudgetKind.TOP_UP, Category.BudgetKind.ADD_MONTHLY}


def settings_response(settings):
    monthly = []
    if settings.start_month is None:
        amounts, _ = monthly_limits(utils.today().replace(day=1), loan_lines={})
        monthly = [
            {"category_id": c.id, "category_name": c.name, "amount_cents": amounts.get(c.id), "kind": c.budget_kind}
            for c in budgeted_categories().filter(budget_kind__in=SWITCH_KINDS).order_by("name")
        ]
    return {
        "start_month": _format_month(settings.start_month),
        "removed_caps": settings.removed_caps,
        "monthly": monthly,
    }


class SwitchOverView(APIView):
    """POST {start_month, kinds: {category id: "top_up" | "add_monthly"}}:
    start envelopes, every pot empty - see "Switching over to envelopes"."""

    def post(self, request):
        settings = BudgetSettings.load()
        if settings.start_month is not None:
            return Response({"detail": "Envelopes have started already."}, status=400)
        try:
            start_month = parse_month(request.data.get("start_month"))
        except ValueError as exc:
            return Response({"start_month": str(exc)}, status=400)
        if start_month is None:
            return Response({"start_month": "Choose the month envelopes start in."}, status=400)
        kinds = request.data.get("kinds") or {}
        if not isinstance(kinds, dict) or any(k not in SWITCH_KINDS for k in kinds.values()):
            return Response({"kinds": "Each monthly budget tops up to or adds its amount."}, status=400)
        monthly = {c.id: c for c in budgeted_categories().filter(budget_kind__in=SWITCH_KINDS)}
        with transaction.atomic():
            for category_id, kind in kinds.items():
                category = monthly.get(int(category_id)) if str(category_id).isdigit() else None
                if category is None:
                    return Response({"kinds": f"No monthly budget {category_id}."}, status=400)
                if category.budget_kind != kind:
                    category.budget_kind = kind
                    category.save(update_fields=["budget_kind", "updated_at"])
            PotFill.objects.all().delete()
            settings.start_month = start_month
            settings.save()
        return Response(settings_response(settings))
