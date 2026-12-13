from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from households.scoping import HouseholdOwned, HouseholdScoped


class Category(HouseholdOwned):
    """Exactly two levels: `parent` is null (top-level) or points at a
    top-level category. A category whose own `parent` is set can never
    itself be used as a parent - enforced here (clean(), a second line
    of defense for non-API writes like the admin) and in
    CategorySerializer.validate_parent (the primary enforcement for the
    API).

    Name uniqueness is per-level, not global: the two partial unique
    constraints below mirror the exact pattern CategoryLimit already
    uses for its default-vs-override limits, for the same reason - a
    plain unique_together on (parent, name) wouldn't stop two top-level
    categories (both parent=NULL) from sharing a name, since SQL treats
    every NULL as distinct from every other NULL.
    """

    name = models.CharField(max_length=255)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.CASCADE, related_name="subcategories"
    )
    # Only a top-level category can be a tab group; its subcategories are
    # the tabs. See budgets/tabs.py and openspec/specs/repayment-tabs.
    is_tab_group = models.BooleanField(default=False)

    class BudgetKind(models.TextChoices):
        """A pot's fill rule, `manual` being No rule, or `income` for a
        category whose money goes to To assign instead of a pot - see
        openspec/specs/envelopes and fill-rules."""

        TOP_UP = "top_up"
        ADD_MONTHLY = "add_monthly"
        SAVE_UP = "save_up"
        YEARLY = "yearly"
        # By date: one amount due on a day and month each year.
        TARGET = "target"
        # A list of fixed monthly bills - see budgets/bills.py.
        BILLS = "bills"
        # No rule: proposes only what brings the pot back to zero.
        MANUAL = "manual"
        INCOME = "income"

    # Top up to, Add each month and Save up to amounts live in CategoryLimit,
    # yearly ones in YearlyBudget, bills in Bill - see openspec/specs/fill-rules.
    budget_kind = models.CharField(max_length=16, choices=BudgetKind.choices, default=BudgetKind.MANUAL)
    # A top-level category's choice: one pot for itself and its subcategories,
    # or a group of their own pots - see "A parent covers its subcategories or
    # groups them". A parent with a rule always covers.
    covers_subcategories = models.BooleanField(default=False, db_default=False)
    # A reserve pot, like the household buffer: its money counts as free
    # money, and its total (balance plus linked off-budget accounts, see
    # ReserveAccount) is held against its goal - see openspec/specs/envelopes,
    # "Reserve pots". The goal is set exactly when it is a reserve.
    is_reserve = models.BooleanField(default=False, db_default=False)
    reserve_goal_cents = models.BigIntegerField(null=True, blank=True)
    # Money out here builds wealth rather than being spent, like pension -
    # see openspec/specs/dashboard, "The saving share of money out".
    counts_as_saving = models.BooleanField(default=False, db_default=False)
    # A Top up to, Add each month or Save up to rule can fill a percentage of
    # its amount while a reserve is below its goal - see
    # openspec/specs/fill-rules, "A condition on a reserve". Both are set or
    # both are null; a change of kind clears them (see save()).
    condition_reserve = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="conditioned_pots"
    )
    condition_percent = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MaxValueValidator(99)]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"
        constraints = [
            models.UniqueConstraint(
                fields=["household", "name"],
                condition=models.Q(parent__isnull=True),
                name="unique_top_level_category_name",
            ),
            models.UniqueConstraint(
                fields=["parent", "name"],
                condition=models.Q(parent__isnull=False),
                name="unique_subcategory_name_per_parent",
            ),
        ]

    def __str__(self):
        return self.name

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._loaded_kind = instance.__dict__.get("budget_kind")
        return instance

    def save(self, *args, **kwargs):
        """A condition belongs to the rule it was set on: switching kind, or
        a kind that takes none, drops it."""
        loaded = getattr(self, "_loaded_kind", None)
        changed = loaded is not None and loaded != self.budget_kind
        if (changed or self.budget_kind not in CONDITION_KINDS) and (
            self.condition_reserve_id is not None or self.condition_percent is not None
        ):
            self.clear_condition()
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = {*update_fields, "condition_reserve", "condition_percent"}
        super().save(*args, **kwargs)
        self._loaded_kind = self.budget_kind

    def clear_condition(self):
        self.condition_reserve = None
        self.condition_percent = None

    @property
    def is_tab(self):
        return self.parent_id is not None and self.parent.is_tab_group

    def clean(self):
        if self.parent_id is not None:
            if self.parent_id == self.id:
                raise ValidationError({"parent": "A category cannot be its own parent."})
            if self.parent.parent_id is not None:
                raise ValidationError(
                    {"parent": "A subcategory cannot itself be used as a parent (two levels max)."}
                )


class ReserveAccount(HouseholdScoped):
    """An off-budget account whose value counts toward a reserve's total. An
    account counts toward one reserve at most; archiving it drops the link."""

    household_path = "category__household"

    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="reserve_links")
    account = models.OneToOneField("accounts.Account", on_delete=models.CASCADE, related_name="reserve_link")

    class Meta:
        ordering = ["account__name", "id"]

    def __str__(self):
        return f"{self.category.name}: {self.account.name}"


class CategoryLimit(HouseholdScoped):
    """A monthly spending limit for a category.

    `month` holds the first-of-month date of a specific override, or
    NULL for a default limit (used by any month with no override of its
    own). A category can have several defaults, each from its `from_month`
    on. The two partial unique constraints below
    enforce "at most one default per category" and "at most one override
    per category per month" - a plain unique_together on (category,
    month) wouldn't do this, since SQL treats every NULL as distinct from
    every other NULL.
    """

    household_path = "category__household"

    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="limits")
    month = models.DateField(null=True, blank=True)
    # A default's first month, or null for "from the start": a month uses the
    # latest default from it or before - see summary.default_in_effect and
    # openspec/specs/budgets, "A default limit applies from a month on".
    # Always null on an override.
    from_month = models.DateField(null=True, blank=True)
    limit_cents = models.BigIntegerField()
    # Save up to's maximum, on a default row, so it has the amount's history.
    cap_cents = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["category"],
                condition=models.Q(month__isnull=True, from_month__isnull=True),
                name="unique_default_limit_per_category",
            ),
            models.UniqueConstraint(
                fields=["category", "from_month"],
                condition=models.Q(month__isnull=True, from_month__isnull=False),
                name="unique_default_limit_per_category_from_month",
            ),
            models.UniqueConstraint(
                fields=["category", "month"],
                condition=models.Q(month__isnull=False),
                name="unique_month_override_per_category",
            ),
        ]

    def __str__(self):
        if self.month is not None:
            scope = self.month.isoformat()
        else:
            scope = "default" if self.from_month is None else f"default from {self.from_month.isoformat()}"
        return f"{self.category.name} ({scope}): {self.limit_cents}"


class YearlyBudget(HouseholdScoped):
    """A yearly or yearly-on-a-date budget's values from `from_year` on.

    One row per year in which the values changed: year Y uses the row
    with the largest from_year <= Y, or the oldest row when none is that
    early, so a budget always covers whole years. Editing writes the
    current year's row, which keeps earlier years as they were and gives
    one history line per year. The due fields are null for a plain
    yearly budget.
    """

    household_path = "category__household"

    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="yearly_budgets")
    from_year = models.PositiveSmallIntegerField()
    amount_cents = models.BigIntegerField()
    due_month = models.PositiveSmallIntegerField(null=True, blank=True)
    due_day = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-from_year"]
        constraints = [
            models.UniqueConstraint(fields=["category", "from_year"], name="unique_yearly_budget_per_year"),
        ]

    def __str__(self):
        return f"{self.category.name} ({self.from_year}+): {self.amount_cents}"


class Bill(HouseholdScoped):
    """One fixed monthly bill of a Bills category: its amount, due on `day`
    (the month's last day when it has fewer days). It counts from
    `from_month`, the first of the month it was added, through
    `until_month` when it has ended. See openspec/specs/bill-budgets."""

    household_path = "category__household"

    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="bills")
    name = models.CharField(max_length=255)
    day = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(31)])
    amount_cents = models.BigIntegerField(validators=[MinValueValidator(1)])
    from_month = models.DateField()
    # The last month it counts in, or null while it runs on. Changing a bill
    # from a month on ends it the month before and starts a new one.
    until_month = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["day", "id"]

    def counts_in(self, month):
        return self.from_month <= month and (self.until_month is None or month <= self.until_month)

    def __str__(self):
        return f"{self.category.name}: {self.name} on the {self.day}"


# Rules whose amount lives in CategoryLimit, with its default history and
# month overrides.
AMOUNT_KINDS = {Category.BudgetKind.TOP_UP, Category.BudgetKind.ADD_MONTHLY, Category.BudgetKind.SAVE_UP}
# Rules that can fill less while a reserve is below its goal.
CONDITION_KINDS = AMOUNT_KINDS
YEARLY_KINDS = {Category.BudgetKind.YEARLY, Category.BudgetKind.TARGET}
# Kinds without a fill rule: a pot without a rule, and Income, which has no pot.
NO_RULE_KINDS = {Category.BudgetKind.MANUAL, Category.BudgetKind.INCOME}


class PotFill(HouseholdScoped):
    """What was put into a pot in one month: one row per pot per month, a
    missing row meaning 0. Balances, To assign and the shortfall are worked
    out from these and the transactions - see openspec/specs/envelopes."""

    household_path = "category__household"

    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="fills")
    month = models.DateField()
    amount_cents = models.BigIntegerField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["month", "category_id"]
        constraints = [
            models.UniqueConstraint(fields=["category", "month"], name="unique_fill_per_pot_per_month"),
        ]

    def __str__(self):
        return f"{self.category.name} {self.month.isoformat()[:7]}: {self.amount_cents}"


class BudgetSettings(HouseholdScoped):
    """A household's one row of budget-wide settings; read with `load()`.

    `start_month` is the first-of-month date budgeting by year starts
    from, or null for "every year counts in full".
    """

    household = models.OneToOneField("households.Household", on_delete=models.PROTECT, related_name="+")
    start_month = models.DateField(null=True, blank=True)
    # Subcategory budgets the switch-over removed because their parent had a
    # budget: [{"category_id", "name", "parent_name", "held"}].
    removed_caps = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name_plural = "budget settings"

    @classmethod
    def load(cls):
        settings, _created = cls.objects.get_or_create()
        return settings

    def __str__(self):
        return f"Budgeting from {self.start_month}" if self.start_month else "Budgeting from the start"


class YearPlan(HouseholdOwned):
    """A plan for one calendar year - see openspec/specs/year-plans.

    A "current" row only holds Current's income lines for the year: Current's
    budgets are always read from the real budget. A draft holds its own
    PlanBudgets and income lines from `from_month` (1-12) on; applying it
    makes it "applied", read-only, kept as a record.
    """

    class Kind(models.TextChoices):
        CURRENT = "current"
        DRAFT = "draft"
        APPLIED = "applied"

    year = models.PositiveSmallIntegerField()
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.DRAFT)
    name = models.CharField(max_length=255, blank=True)
    from_month = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(12)])
    # When the draft was copied, so rows whose real budget changed since can
    # be flagged (see PlanBudget.base).
    copied_at = models.DateTimeField(null=True, blank=True)
    applied_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["household", "year"],
                condition=models.Q(kind="current"),
                name="unique_current_plan_per_year",
            ),
        ]

    def __str__(self):
        return f"{self.year} {self.kind}: {self.name}"


class PlanBudget(HouseholdScoped):
    """A draft's budget for one category, in the shape of the budget editor:
    a kind ("none" for no rule), a monthly default with exceptions per
    month ("1".."12" -> cents), or a yearly amount and due date. `base` is
    Current's budget for the category when it was copied (see plans.py)."""

    household_path = "plan__household"

    # A draft without a rule for the category; applying it leaves a pot
    # without a rule (Category.BudgetKind.MANUAL).
    NONE = "none"
    KIND_CHOICES = [(NONE, "No rule"), *Category.BudgetKind.choices]

    plan = models.ForeignKey(YearPlan, on_delete=models.CASCADE, related_name="budgets")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="plan_budgets")
    kind = models.CharField(max_length=16, choices=KIND_CHOICES)
    default_cents = models.BigIntegerField(null=True, blank=True)
    cap_cents = models.BigIntegerField(null=True, blank=True)
    month_cents = models.JSONField(default=dict, blank=True)
    amount_cents = models.BigIntegerField(null=True, blank=True)
    due_month = models.PositiveSmallIntegerField(null=True, blank=True)
    due_day = models.PositiveSmallIntegerField(null=True, blank=True)
    base = models.JSONField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["plan", "category"], name="unique_plan_budget_per_category"),
        ]

    def __str__(self):
        return f"{self.plan}: {self.category.name} ({self.kind})"


class PlanBill(HouseholdScoped):
    """A bill in a draft's Bills budget, counting from `from_month` (1-12) of
    the plan's year through `until_month`, or keeping going when that is
    null."""

    household_path = "plan_budget__plan__household"

    plan_budget = models.ForeignKey(PlanBudget, on_delete=models.CASCADE, related_name="bills")
    name = models.CharField(max_length=255)
    day = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(31)])
    amount_cents = models.BigIntegerField(validators=[MinValueValidator(1)])
    from_month = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(12)])
    until_month = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(12)]
    )

    class Meta:
        ordering = ["day", "id"]

    def counts_in(self, month):
        return self.from_month <= month and (self.until_month is None or month <= self.until_month)

    def __str__(self):
        return f"{self.plan_budget}: {self.name} on the {self.day}"


class IncomeLine(HouseholdScoped):
    """Planned income, in plans only: `amount_cents` a month or a year, plus
    one-off amounts in given months (`extra`: "1".."12" -> cents). Its
    category, when set, gives its actual figure."""

    household_path = "plan__household"

    class Per(models.TextChoices):
        MONTH = "month"
        YEAR = "year"

    plan = models.ForeignKey(YearPlan, on_delete=models.CASCADE, related_name="income_lines")
    name = models.CharField(max_length=255)
    amount_cents = models.BigIntegerField(validators=[MinValueValidator(0)])
    per = models.CharField(max_length=5, choices=Per.choices, default=Per.MONTH)
    extra = models.JSONField(default=dict, blank=True)
    category = models.ForeignKey(
        Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="income_lines"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def year_cents(self):
        base = self.amount_cents * 12 if self.per == self.Per.MONTH else self.amount_cents
        return base + sum(int(v) for v in self.extra.values())

    def __str__(self):
        return f"{self.plan}: {self.name}"
