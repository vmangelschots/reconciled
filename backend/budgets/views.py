from datetime import date

from django.db import transaction
from django.db.models import Count, Sum
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from transactions.models import Transaction

from . import utils
from .bill_changes import apply_bills
from .conditions import ConditionError, dependents, drop_conditions_on, parse_condition, set_condition
from .covering import CoverError, combine, split, split_preview
from .defaults import set_default
from .loan_categories import active_loans, loan_categories
from .models import AMOUNT_KINDS, BUFFER_KINDS, NO_RULE_KINDS, YEARLY_KINDS, Bill, BudgetSettings, Category, CategoryLimit, PotFill, YearlyBudget
from .envelopes import budget_money, outflow_by_category, pot_of
from .plans import add_months
from .summary import budgeted_categories, monthly_limits
from .serializers import CategorySerializer
from .utils import parse_due, parse_month

Kind = Category.BudgetKind
ALL_KINDS = set(Kind.values)


def rule_conflict(category):
    """Why `category` can't get a fill rule, or None: a covering parent holds
    the rule for its subcategories, and a parent can't cover while one of
    them has a rule - see openspec/specs/envelopes, "A rule on a parent or on
    its subcategories"."""
    parent = category.parent
    if parent is not None and parent.covers_subcategories:
        return f"{parent.name} holds the rule, and its subcategories spend from its pot."
    if parent is not None and parent.budget_kind == Kind.INCOME:
        return f"{parent.name} is Income, and so are its subcategories."
    subs = [s.name for s in category.subcategories.exclude(budget_kind__in=NO_RULE_KINDS).order_by("name")]
    if subs:
        return f"Its subcategories {', '.join(subs)} have rules. A parent with a rule covers its subcategories."
    return None


def income_conflict(category):
    """Why `category` can't be Income, or None - see "Income categories"."""
    parent = category.parent
    if parent is not None and parent.covers_subcategories:
        return f"{parent.name} covers its subcategories, so {category.name} spends from its pot."
    subs = [s.name for s in category.subcategories.exclude(budget_kind__in=NO_RULE_KINDS).order_by("name")]
    if subs:
        return f"Its subcategories {', '.join(subs)} have rules, so it can't be Income."
    return None


def remove_rule(category):
    """Drop a pot's rule and what it holds, keeping its fills, its balance
    and whether it covers - see "Remove a category's budget"."""
    category.limits.all().delete()
    category.yearly_budgets.all().delete()
    category.bills.all().delete()
    category.budget_kind = Kind.MANUAL
    category.save(update_fields=["budget_kind", "updated_at"])


def make_income(category):
    """Make `category` Income: no pot, so its fills go and its balance is
    To assign's again; its subcategories are Income too."""
    from .reserves import clear_reserve

    for each in [category, *category.subcategories.all()]:
        clear_reserve(each)
        each.limits.all().delete()
        each.yearly_budgets.all().delete()
        each.bills.all().delete()
        each.fills.all().delete()
    category.subcategories.update(budget_kind=Kind.INCOME, counts_as_saving=False)
    category.counts_as_saving = False
    category.budget_kind = Kind.INCOME
    category.covers_subcategories = False
    category.save(update_fields=["budget_kind", "covers_subcategories", "counts_as_saving", "updated_at"])


def cover_subcategories(category):
    """A top-level category with a rule covers its subcategories, their
    fills joining its own - see "A rule on a parent or on its
    subcategories"."""
    if category.parent_id is None and not category.covers_subcategories and category.subcategories.exists():
        combine(category)


# A loan's payment category takes its budget from the loans - see
# openspec/specs/bill-budgets.
LOAN_SET = "Its loans set this budget. Change it on the loan."
# A buffer's goal is its rule's maximum - see openspec/specs/envelopes,
# "Buffer pots".
BUFFER_KEEPS_ITS_RULE = "{name} is a buffer, which saves up to a goal. Unmark it as a buffer first."


def loans_by_category():
    """{category id: [{account_id, name}]} for loans on active accounts."""
    result = {}
    for loan in active_loans().exclude(payment_category=None).select_related("account").order_by("account__name"):
        result.setdefault(loan.payment_category_id, []).append({"account_id": loan.account_id, "name": loan.account.name})
    return result


class Refused(Exception):
    """A change a category can't take; `data` is the 400 answer."""

    def __init__(self, data):
        super().__init__(str(data))
        self.data = data


def apply_limit(category, data):
    """PUT .../limit/: (month, limit), month None for the default."""
    if category.is_tab_group or category.is_tab:
        raise Refused({"detail": "Tabs aren't budgeted, so they take no limit."})
    if category.id in loan_categories():
        raise Refused({"detail": LOAN_SET})
    if category.budget_kind == Kind.INCOME:
        raise Refused({"detail": f"{category.name} is Income, so it takes no amount."})
    if category.budget_kind == Kind.MANUAL:
        # An amount on a pot without a rule gives it Top up to - see
        # openspec/specs/budgets, "Set monthly limit per category".
        conflict = rule_conflict(category)
        if conflict:
            raise Refused({"detail": conflict})
    elif category.budget_kind not in AMOUNT_KINDS:
        raise Refused(
            {"detail": "Only a Top up to, Add each month or Save up to pot takes a monthly amount."}
        )
    limit_cents = data.get("limit_cents")
    if limit_cents is None:
        raise Refused({"limit_cents": "This field is required."})
    try:
        month = parse_month(data.get("month"))
    except ValueError as exc:
        raise Refused({"month": str(exc)})
    try:
        in_effect = parse_month(data.get("in_effect")) or utils.today().replace(day=1)
    except ValueError as exc:
        raise Refused({"in_effect": str(exc)})

    if category.budget_kind == Kind.MANUAL:
        category.budget_kind = Kind.TOP_UP
        category.save(update_fields=["budget_kind", "updated_at"])
        cover_subcategories(category)
    if month is None:
        limit = set_default(category, limit_cents, in_effect)
    else:
        limit, _created = CategoryLimit.objects.update_or_create(
            category=category, month=month, defaults={"limit_cents": limit_cents}
        )
    return month, limit


def apply_rule(category, data):
    """PUT .../budget/: switch the fill rule, set its amounts or condition."""
    if category.is_tab_group or category.is_tab:
        raise Refused({"detail": "Tabs aren't budgeted, so they take no budget."})
    if category.id in loan_categories():
        raise Refused({"detail": LOAN_SET})
    kind = data.get("kind")
    if kind not in ALL_KINDS:
        raise Refused({"kind": "Must be one of: " + ", ".join(sorted(ALL_KINDS)) + "."})
    # A condition given with the rule replaces the pot's; without one, it
    # stays while the kind does - see "A condition on a reserve".
    has_condition = "condition" in data
    try:
        condition = parse_condition(category, kind, data.get("condition"))
    except ConditionError as exc:
        raise Refused({"condition": str(exc)})
    if has_condition and kind == category.budget_kind and "amount_cents" not in data:
        # Only the condition changes; the rule and its amounts stay.
        set_condition(category, condition)
        return
    if category.is_reserve and kind not in BUFFER_KINDS:
        raise Refused({"detail": BUFFER_KEEPS_ITS_RULE.format(name=category.name)})
    if kind == Kind.MANUAL:
        with transaction.atomic():
            remove_rule(category)
        return
    if kind == Kind.INCOME:
        conflict = income_conflict(category)
        if conflict:
            raise Refused({"detail": conflict})
        with transaction.atomic():
            make_income(category)
        return
    if category.budget_kind in NO_RULE_KINDS:
        conflict = rule_conflict(category)
        if conflict:
            raise Refused({"detail": conflict})
    amount_cents = data.get("amount_cents")
    if amount_cents is not None and (not isinstance(amount_cents, int) or amount_cents < 0):
        raise Refused({"amount_cents": "Must be a whole number of cents, 0 or more."})
    cap_cents = data.get("cap_cents")
    if kind == Category.BudgetKind.SAVE_UP:
        if amount_cents is None:
            raise Refused({"amount_cents": "Save up to needs an amount a month."})
        if not isinstance(cap_cents, int) or isinstance(cap_cents, bool):
            raise Refused({"cap_cents": "Save up to needs a maximum."})
        if cap_cents < amount_cents:
            raise Refused({"cap_cents": "The maximum can't be below the amount a month."})
    due = (None, None)
    if kind in YEARLY_KINDS and amount_cents is None:
        raise Refused({"amount_cents": "A yearly budget needs an amount."})
    if kind == Category.BudgetKind.TARGET:
        if not data.get("due"):
            raise Refused({"due": "A yearly budget on a date needs a due date."})
        try:
            due = parse_due(data["due"])
        except ValueError as exc:
            raise Refused({"due": str(exc)})

    with transaction.atomic():
        # Bills belong to the Bills kind only; any other kind's amounts
        # go when switching to Bills - see openspec/specs/bill-budgets.
        if kind != Category.BudgetKind.BILLS:
            category.bills.all().delete()
        if category.budget_kind == Kind.INCOME:
            # Out of Income: its subcategories become part of its pot.
            category.subcategories.update(budget_kind=Kind.MANUAL)
        if kind == Kind.BILLS:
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
        cover_subcategories(category)
        if has_condition:
            set_condition(category, condition)


def clean_bills(category, month, lines):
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


def apply_bill_lines(category, data):
    """PUT .../bills/: a Bills category's bills from a month on."""
    if category.id in loan_categories():
        raise Refused({"detail": LOAN_SET})
    if category.budget_kind != Category.BudgetKind.BILLS:
        raise Refused({"detail": "Only a Bills category takes bills."})
    try:
        month = parse_month(data.get("month")) or utils.today().replace(day=1)
    except ValueError as exc:
        raise Refused({"month": str(exc)})
    lines = data.get("bills")
    if not isinstance(lines, list):
        raise Refused({"bills": "Must be a list of bills."})
    errors, cleaned = clean_bills(category, month, lines)
    if errors:
        raise Refused({"bills": errors})
    with transaction.atomic():
        apply_bills(category, month, cleaned)


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer

    def get_queryset(self):
        return (
            Category.objects.select_related("parent", "condition_reserve")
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
        with transaction.atomic():
            drop_conditions_on(category)
            return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["put"], url_path="limit")
    def set_limit(self, request, pk=None):
        """Set a specific month's override (month="YYYY-MM"), or with month
        omitted/null the default in effect in `in_effect` ("YYYY-MM",
        default: this month), from the month it started in until the next
        change - see openspec/specs/budgets."""
        category = self.get_object()
        try:
            month, limit = apply_limit(category, request.data)
        except Refused as exc:
            return Response(exc.data, status=400)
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
        try:
            apply_rule(category, request.data)
        except Refused as exc:
            return Response(exc.data, status=400)
        return self._category_response(category)

    @set_budget.mapping.delete
    def remove_budget(self, request, pk=None):
        """Remove a pot's rule, whatever it is: its amounts, yearly amounts
        and history, and bills go; its fills, balance and covering stay - see
        openspec/specs/budgets, "Remove a category's budget"."""
        category = self.get_object()
        if category.is_tab_group or category.is_tab:
            return Response({"detail": "Tabs aren't budgeted, so they have no budget to remove."}, status=400)
        if category.id in loan_categories():
            return Response({"detail": LOAN_SET}, status=400)
        if category.budget_kind == Kind.INCOME:
            return Response({"detail": f"{category.name} is Income, so it has no rule to remove."}, status=400)
        if category.is_reserve:
            return Response({"detail": BUFFER_KEEPS_ITS_RULE.format(name=category.name)}, status=400)
        with transaction.atomic():
            remove_rule(category)
        return self._category_response(category)

    @set_budget.mapping.get
    def removal(self, request, pk=None):
        """What removing the rule takes away, for the dialog that asks first:
        {override_count, year_count, bill_count}, and for making it Income
        {fill_count, balance_cents} - the fills go and the balance goes back
        to To assign. See "Removing a budget asks first" and "Income
        categories"."""
        category = self.get_object()
        start = BudgetSettings.load().start_month
        balance = 0
        if start is not None and category.budget_kind != Kind.INCOME:
            categories = list(budgeted_categories())
            mapping = pot_of(categories)
            balance = (category.fills.filter(month__gte=start).aggregate(total=Sum("amount_cents"))["total"] or 0) - sum(
                cents for cid, cents in outflow_by_category(start).items() if mapping.get(cid) == category.id
            )
        return Response(
            {
                "fill_count": category.fills.count(),
                "override_count": category.limits.filter(month__isnull=False).count(),
                "year_count": category.yearly_budgets.count(),
                "bill_count": category.bills.count(),
                "balance_cents": balance,
            }
        )

    @action(detail=True, methods=["post"], url_path="combine")
    def combine(self, request, pk=None):
        """Make one pot for a parent and its subcategories - see "Make one
        pot or split it"."""
        category = self.get_object()
        try:
            with transaction.atomic():
                combine(category)
        except CoverError as exc:
            return Response({"detail": str(exc)}, status=400)
        return self._category_response(category)

    @action(detail=True, methods=["post"], url_path="split")
    def split(self, request, pk=None):
        """Split a covering parent into subcategory pots."""
        category = self.get_object()
        try:
            split(category)
        except CoverError as exc:
            return Response({"detail": str(exc)}, status=400)
        return self._category_response(category)

    @split.mapping.get
    def split_preview(self, request, pk=None):
        """{pots: [{category_id, category_name, balance_cents}]}: what each
        pot will hold after splitting, for the dialog."""
        category = self.get_object()
        try:
            return Response({"pots": split_preview(category)})
        except CoverError as exc:
            return Response({"detail": str(exc)}, status=400)

    @action(detail=True, methods=["get"], url_path="reserve")
    def reserve(self, request, pk=None):
        """{dependents: [{category_id, category_name}]}: the pots that fill
        less while this reserve is below its goal, for the dialog before
        unmarking it - see "Unmarking a reserve that others depend on"."""
        category = self.get_object()
        return Response(
            {"dependents": [{"category_id": c.id, "category_name": c.name} for c in dependents(category)]}
        )

    @action(detail=True, methods=["put"], url_path="sheet")
    def save_sheet(self, request, pk=None):
        """Save a budget sheet's changes, all or none: {month, rule, limit,
        bills, is_reserve, counts_as_saving}, each only when it changed.
        `rule` is PUT .../budget/'s body, `limit` PUT .../limit/'s, `bills`
        PUT .../bills/'s lines, from `month` on. See
        openspec/specs/budget-overview, "The budget sheet saves everything or
        nothing"."""
        data = request.data
        category = self.get_object()
        if category.is_tab_group or category.is_tab:
            return Response({"detail": "Tabs aren't budgeted, so they have no budget to save."}, status=400)
        for part in ("rule", "limit"):
            if part in data and not isinstance(data[part], dict):
                return Response({part: "Must be an object."}, status=400)
        for flag in ("is_reserve", "counts_as_saving"):
            if flag in data and not isinstance(data[flag], bool):
                return Response({flag: "Must be true or false."}, status=400)

        def set_flag(**flag):
            serializer = CategorySerializer(
                self.get_object(), data=flag, partial=True, context=self.get_serializer_context()
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()

        # A buffer needs a rule with a maximum, so unmarking comes before the
        # rule and marking after it. Each step reads the category again, as
        # the one before may have changed its amounts or bills.
        try:
            with transaction.atomic():
                if data.get("is_reserve") is False:
                    set_flag(is_reserve=False)
                if "rule" in data:
                    apply_rule(self.get_object(), data["rule"])
                if "limit" in data:
                    apply_limit(self.get_object(), data["limit"])
                if "bills" in data:
                    apply_bill_lines(self.get_object(), {"month": data.get("month"), "bills": data["bills"]})
                if data.get("is_reserve") is True:
                    set_flag(is_reserve=True)
                if "counts_as_saving" in data:
                    set_flag(counts_as_saving=data["counts_as_saving"])
        except Refused as exc:
            return Response(exc.data, status=400)
        return self._category_response(category)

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
        try:
            apply_bill_lines(category, request.data)
        except Refused as exc:
            return Response(exc.data, status=400)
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


def _format_month(value):
    return value.isoformat()[:7] if value else None


class BudgetSettingsView(APIView):
    """The envelopes' start month - see openspec/specs/envelopes, "The start
    month". GET: {start_month, removed_caps, monthly}, `monthly` being the
    budgets the switch-over asks about. PUT {start_month, confirm}: moves it.
    It can't be cleared, and moving it later answers 400 with the fills it
    would remove until `confirm` is true."""

    def get(self, request):
        """?start_month=YYYY-MM: the month the Income suggestions look back
        from, next month by default."""
        try:
            before = parse_month(request.query_params.get("start_month"))
        except ValueError as exc:
            return Response({"start_month": str(exc)}, status=400)
        return Response(settings_response(BudgetSettings.load(), before))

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
                status=400,
            )
        with transaction.atomic():
            removed.delete()
            settings.start_month = start_month
            settings.save()
        return Response(settings_response(settings))


SWITCH_KINDS = {Category.BudgetKind.TOP_UP, Category.BudgetKind.ADD_MONTHLY}


def income_suggestions(before):
    """Categories that brought in more than they spent in the twelve months
    before `before`, for the switch-over to offer as Income - see "Income
    suggested at the switch-over". Covered subcategories spend from their
    parent's pot, so they aren't offered; neither are pots with a rule."""
    since = date(before.year - 1, before.month, 1)
    categories = list(budgeted_categories().select_related("parent"))
    net = {
        r["category_id"]: r["total"]
        for r in Transaction.objects.counted_rows().excluding_adjustments()
        .filter(category__in=categories, date__gte=since, date__lt=before)
        .values("category_id").annotate(total=Sum("amount_cents"))
    }
    return [
        {"category_id": c.id, "category_name": c.name, "parent_name": c.parent.name if c.parent else None,
         "in_cents": net[c.id]}
        for c in sorted(categories, key=lambda c: (c.parent.name.lower() if c.parent else "", c.name.lower()))
        if net.get(c.id, 0) > 0
        and c.budget_kind == Kind.MANUAL
        and not (c.parent is not None and (c.parent.covers_subcategories or c.parent.budget_kind == Kind.INCOME))
    ]


def settings_response(settings, before=None):
    monthly = []
    income = []
    if settings.start_month is None:
        this_month = utils.today().replace(day=1)
        income = income_suggestions(before or add_months(this_month, 1))
        amounts, _ = monthly_limits(utils.today().replace(day=1), loan_lines={})
        monthly = [
            {"category_id": c.id, "category_name": c.name, "amount_cents": amounts.get(c.id), "kind": c.budget_kind}
            for c in budgeted_categories().filter(budget_kind__in=SWITCH_KINDS).order_by("name")
        ]
    return {
        "start_month": _format_month(settings.start_month),
        "removed_caps": settings.removed_caps,
        "monthly": monthly,
        "income_suggestions": income,
        # What To assign starts with: all the Everyday and Savings money,
        # for the switch-over's "Good to know".
        "budget_money_cents": budget_money() if settings.start_month is None else None,
    }


class SwitchOverView(APIView):
    """POST {start_month, kinds: {category id: "top_up" | "add_monthly"},
    income: [category id]}: start envelopes, every pot empty, the listed
    categories Income - see "Switching over to envelopes" and "Income
    suggested at the switch-over"."""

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
        income_ids = request.data.get("income") or []
        if not isinstance(income_ids, list) or not all(isinstance(i, int) for i in income_ids):
            return Response({"income": "A list of category ids."}, status=400)
        income = list(budgeted_categories().filter(id__in=income_ids).select_related("parent"))
        if len(income) != len(set(income_ids)):
            return Response({"income": "Not every category to make Income exists."}, status=400)
        for category in income:
            conflict = income_conflict(category)
            if conflict:
                return Response({"income": conflict}, status=400)
        with transaction.atomic():
            for category_id, kind in kinds.items():
                category = monthly.get(int(category_id)) if str(category_id).isdigit() else None
                if category is None:
                    return Response({"kinds": f"No monthly budget {category_id}."}, status=400)
                if category.budget_kind != kind:
                    category.budget_kind = kind
                    category.save(update_fields=["budget_kind", "updated_at"])
            for category in income:
                make_income(category)
            PotFill.objects.all().delete()
            settings.start_month = start_month
            settings.save()
        return Response(settings_response(settings))
