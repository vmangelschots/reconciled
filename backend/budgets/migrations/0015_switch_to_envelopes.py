"""Budgets become envelopes - see openspec/changes/envelope-budgeting.

Forwards, per household:
- a monthly category with any limit gets the Top up to rule, one without any
  has no pot ("none");
- a subcategory with a budget under a parent with one (a cap) loses its
  budget, and is recorded in BudgetSettings.removed_caps for the
  switch-over to show. A loan's payment category is never touched: its
  loans set it;
- draft plan budgets follow the same two rules;
- the start month is cleared, so every household goes through the
  switch-over and picks when its envelopes start.

Backwards maps every rule to monthly. Removed caps don't come back.
"""

from django.db import migrations

AMOUNT_KINDS = {"top_up", "add_monthly", "save_up"}


def _held(category, limits, yearly, bills):
    """What a removed budget held, in words, for the switch-over."""
    if category.budget_kind in AMOUNT_KINDS or category.budget_kind == "monthly":
        default = next((l for l in limits if l.month is None), None)
        return f"€{default.limit_cents / 100:,.2f} a month" if default else "a monthly budget"
    if category.budget_kind in ("yearly", "target"):
        latest = max(yearly, key=lambda y: y.from_year, default=None)
        return f"€{latest.amount_cents / 100:,.2f} a year" if latest else "a yearly budget"
    if category.budget_kind == "bills":
        return f"{len(bills)} bill(s)"
    return "a budget"


def forwards(apps, schema_editor):
    Category = apps.get_model("budgets", "Category")
    CategoryLimit = apps.get_model("budgets", "CategoryLimit")
    YearlyBudget = apps.get_model("budgets", "YearlyBudget")
    Bill = apps.get_model("budgets", "Bill")
    BudgetSettings = apps.get_model("budgets", "BudgetSettings")
    PlanBudget = apps.get_model("budgets", "PlanBudget")
    Loan = apps.get_model("accounts", "Loan")

    with_limits = set(CategoryLimit.objects.values_list("category_id", flat=True))
    for category in Category.objects.filter(budget_kind="monthly"):
        category.budget_kind = "top_up" if category.id in with_limits else "none"
        category.save(update_fields=["budget_kind"])

    loan_categories = set(
        Loan.objects.filter(account__archived=False)
        .exclude(payment_category=None)
        .values_list("payment_category_id", flat=True)
    )
    removed = {}
    for sub in Category.objects.filter(parent__isnull=False).exclude(budget_kind="none").select_related("parent"):
        if sub.parent.budget_kind == "none" or sub.id in loan_categories:
            continue
        limits = list(CategoryLimit.objects.filter(category=sub))
        yearly = list(YearlyBudget.objects.filter(category=sub))
        bills = list(Bill.objects.filter(category=sub))
        removed.setdefault(sub.household_id, []).append(
            {
                "category_id": sub.id,
                "name": sub.name,
                "parent_name": sub.parent.name,
                "held": _held(sub, limits, yearly, bills),
            }
        )
        CategoryLimit.objects.filter(category=sub).delete()
        YearlyBudget.objects.filter(category=sub).delete()
        Bill.objects.filter(category=sub).delete()
        sub.budget_kind = "none"
        sub.save(update_fields=["budget_kind"])

    for plan_budget in PlanBudget.objects.filter(kind="monthly"):
        plan_budget.kind = "top_up" if plan_budget.default_cents is not None or plan_budget.month_cents else "none"
        plan_budget.save(update_fields=["kind"])
    for plan_budget in PlanBudget.objects.exclude(kind="none").select_related("category__parent"):
        parent = plan_budget.category.parent
        if parent is None or plan_budget.category_id in loan_categories:
            continue
        in_draft = PlanBudget.objects.filter(plan_id=plan_budget.plan_id, category=parent).first()
        parent_kind = in_draft.kind if in_draft is not None else parent.budget_kind
        if parent_kind == "none":
            continue
        plan_budget.kind = "none"
        plan_budget.default_cents = plan_budget.amount_cents = None
        plan_budget.due_month = plan_budget.due_day = None
        plan_budget.month_cents = {}
        plan_budget.save()
        plan_budget.bills.all().delete()

    for settings in BudgetSettings.objects.all():
        settings.start_month = None
        settings.removed_caps = removed.pop(settings.household_id, [])
        settings.save(update_fields=["start_month", "removed_caps"])
    for household_id, caps in removed.items():
        BudgetSettings.objects.create(household_id=household_id, removed_caps=caps)


def backwards(apps, schema_editor):
    Category = apps.get_model("budgets", "Category")
    PlanBudget = apps.get_model("budgets", "PlanBudget")
    Category.objects.filter(budget_kind__in=[*AMOUNT_KINDS, "manual", "none"]).update(budget_kind="monthly")
    PlanBudget.objects.filter(kind__in=[*AMOUNT_KINDS, "manual"]).update(kind="monthly")


class Migration(migrations.Migration):
    dependencies = [
        ("budgets", "0014_envelopes"),
        ("accounts", "0009_account_is_off_bank"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
