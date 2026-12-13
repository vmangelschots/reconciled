from rest_framework import serializers

from transactions.models import Transaction

from . import utils
from .models import NO_RULE_KINDS, YEARLY_KINDS, Category, ReserveAccount
from .summary import default_in_effect
from .yearly import values_for_year


Kind = Category.BudgetKind


def format_due(month, day):
    return f"{month:02d}-{day:02d}" if month else None


class CategorySerializer(serializers.ModelSerializer):
    is_tab = serializers.SerializerMethodField()
    # Rows assigned directly to this category, so the settings know when
    # changing a group's kind moves money in or out of the reports.
    transaction_count = serializers.SerializerMethodField()
    # The budget editor reads these to show the current amount and to know
    # what switching kind would remove - see openspec/specs/yearly-budgets.
    yearly = serializers.SerializerMethodField()
    yearly_history = serializers.SerializerMethodField()
    monthly_limits = serializers.SerializerMethodField()
    bills = serializers.SerializerMethodField()
    # The loans that set this category's budget - see
    # openspec/specs/bill-budgets.
    loans = serializers.SerializerMethodField()
    # A reserve's linked off-budget accounts: written as ids, read with names -
    # see openspec/specs/envelopes, "A reserve's linked accounts".
    reserve_account_ids = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False
    )
    reserve_accounts = serializers.SerializerMethodField()
    # Set with the rule through PUT .../budget/ - see "A condition on a reserve".
    condition = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "parent",
            "is_tab_group",
            "is_tab",
            "transaction_count",
            "budget_kind",
            "covers_subcategories",
            "yearly",
            "yearly_history",
            "monthly_limits",
            "bills",
            "loans",
            "is_reserve",
            "reserve_goal_cents",
            "reserve_account_ids",
            "reserve_accounts",
            "counts_as_saving",
            "condition",
            "created_at",
            "updated_at",
        ]
        # The kind changes only through PUT .../budget/, with its amount.
        # Covering changes through POST .../combine/ and .../split/.
        read_only_fields = ["budget_kind", "covers_subcategories", "created_at", "updated_at"]

    def create(self, validated_data):
        """A new category is a pot without a rule; under an Income parent it
        is Income too - see openspec/specs/budgets, "One fill rule per pot"."""
        parent = validated_data.get("parent")
        if parent is not None and parent.budget_kind == Category.BudgetKind.INCOME:
            validated_data["budget_kind"] = Category.BudgetKind.INCOME
        account_ids = validated_data.pop("reserve_account_ids", None)
        category = super().create(validated_data)
        self._save_reserve(category, account_ids)
        return category

    def update(self, instance, validated_data):
        """Moving under an Income parent makes a category Income; moving out
        from under one makes it a pot without a rule."""
        Kind = Category.BudgetKind
        if "parent" in validated_data and validated_data["parent"] != instance.parent:
            new_parent, old_parent = validated_data["parent"], instance.parent
            if new_parent is not None and new_parent.budget_kind == Kind.INCOME:
                instance.fills.all().delete()
                validated_data["budget_kind"] = Kind.INCOME
            elif old_parent is not None and old_parent.budget_kind == Kind.INCOME:
                validated_data["budget_kind"] = Kind.MANUAL
        account_ids = validated_data.pop("reserve_account_ids", None)
        category = super().update(instance, validated_data)
        self._save_reserve(category, account_ids)
        return category

    def _save_reserve(self, category, account_ids):
        """Unmarking a reserve drops its goal and links; a reserve's links
        are replaced by the given accounts when they are given."""
        from .reserves import clear_reserve

        if not category.is_reserve:
            clear_reserve(category)
            return
        if account_ids is not None:
            ReserveAccount.objects.filter(category=category).exclude(account_id__in=account_ids).delete()
            for account_id in account_ids:
                ReserveAccount.objects.get_or_create(category=category, account_id=account_id)

    def get_reserve_accounts(self, category):
        if not category.is_reserve:
            return []
        return [
            {"id": link.account_id, "name": link.account.name}
            for link in sorted(category.reserve_links.all(), key=lambda link: (link.account.name.lower(), link.id))
        ]

    def get_condition(self, category):
        from .conditions import condition_of

        return condition_of(category)

    def get_is_tab(self, category):
        return category.is_tab

    def get_transaction_count(self, category):
        count = getattr(category, "transaction_count", None)
        return category.transactions.count() if count is None else count

    def get_yearly(self, category):
        values = values_for_year(category.yearly_budgets.all(), utils.today().year)
        if values is None or category.budget_kind not in YEARLY_KINDS:
            return None
        return {"amount_cents": values.amount_cents, "due": format_due(values.due_month, values.due_day)}

    def get_yearly_history(self, category):
        rows = sorted(category.yearly_budgets.all(), key=lambda r: -r.from_year)
        return [
            {"from_year": r.from_year, "amount_cents": r.amount_cents, "due": format_due(r.due_month, r.due_day)}
            for r in rows
        ]

    def get_monthly_limits(self, category):
        """`default_cents` is the default in effect this month; `defaults`
        lists every default with the month it applies from (null: from the
        start), oldest first, so the editor can show a viewed month's one."""
        limits = list(category.limits.all())
        defaults = [limit for limit in limits if limit.month is None]
        current = default_in_effect(defaults, utils.today().replace(day=1))
        return {
            "default_cents": current.limit_cents if current else None,
            "cap_cents": current.cap_cents if current else None,
            "defaults": [
                {
                    "from_month": d.from_month.isoformat()[:7] if d.from_month else None,
                    "limit_cents": d.limit_cents,
                    "cap_cents": d.cap_cents,
                }
                for d in sorted(defaults, key=lambda d: (d.from_month is not None, d.from_month))
            ],
            "override_count": sum(1 for limit in limits if limit.month is not None),
        }

    def get_bills(self, category):
        return [
            {
                "id": bill.id,
                "name": bill.name,
                "day": bill.day,
                "amount_cents": bill.amount_cents,
                "from_month": bill.from_month.isoformat()[:7],
            }
            # The bills that count now; earlier and ended ones are history.
            for bill in sorted(category.bills.all(), key=lambda b: (b.day, b.id))
            if bill.counts_in(utils.today().replace(day=1))
        ]

    def get_loans(self, category):
        loans = self.context.get("loans")
        if loans is None:
            from .views import loans_by_category

            loans = self.context["loans"] = loans_by_category()
        return loans.get(category.id, [])

    def validate_parent(self, parent):
        if parent is None:
            return parent
        if self.instance is not None and parent.id == self.instance.id:
            raise serializers.ValidationError("A category cannot be its own parent.")
        if parent.parent_id is not None:
            raise serializers.ValidationError(
                "A subcategory cannot itself be used as a parent (two levels max)."
            )
        return parent

    def validate(self, attrs):
        # DRF auto-generates a UniqueValidator from a field-level
        # unique=True, but name's uniqueness is now two conditional
        # Meta.constraints (per-level), which DRF does not introspect -
        # without this, a duplicate name hits the database's
        # IntegrityError directly and surfaces as a raw 500.
        name = attrs["name"] if "name" in attrs else getattr(self.instance, "name", None)
        parent = attrs["parent"] if "parent" in attrs else getattr(self.instance, "parent", None)
        if name is not None:
            clash = Category.objects.filter(name=name, parent=parent)
            if self.instance is not None:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError(
                    {"name": "A category with this name already exists at this level."}
                )
        self._validate_pots(parent)
        self._validate_reserve(attrs, parent)
        self._validate_saving(attrs, parent)
        self._validate_tab_group(attrs, parent)
        self._validate_covered_tabs(attrs, parent)
        return attrs

    def _validate_pots(self, parent):
        """A category with a rule can't move under a parent that covers its
        subcategories - see openspec/specs/envelopes, "A rule on a parent or
        on its subcategories"."""
        instance = self.instance
        if instance is None or parent is None or parent.id == instance.parent_id:
            return
        if instance.budget_kind not in NO_RULE_KINDS and parent.covers_subcategories:
            raise serializers.ValidationError(
                {"parent": f"{parent.name} holds the rule for its subcategories, so a category with its own rule can't go under it."}
            )

    def _value(self, attrs, name, default=None):
        return attrs[name] if name in attrs else getattr(self.instance, name, default)

    def _validate_reserve(self, attrs, parent):
        """A reserve is a pot with a goal above zero, linked only to active
        accounts outside the budget, each in one reserve at most - see
        openspec/specs/envelopes, "Reserve pots"."""
        from .reserves import linkable_accounts

        if not self._value(attrs, "is_reserve", False):
            attrs.pop("reserve_account_ids", None)
            if "is_reserve" in attrs:
                attrs["reserve_goal_cents"] = None
            return
        name = self._value(attrs, "name", "This category")
        kind = getattr(self.instance, "budget_kind", Kind.MANUAL)
        if kind == Kind.INCOME or (parent is not None and parent.budget_kind == Kind.INCOME):
            raise serializers.ValidationError({"is_reserve": f"{name} is Income, so it has no pot to be a reserve."})
        if parent is not None and parent.covers_subcategories and kind in NO_RULE_KINDS:
            raise serializers.ValidationError(
                {"is_reserve": f"{name} spends from {parent.name}'s pot, so it can't be a reserve itself."}
            )
        if self.instance is not None and (self.instance.is_tab or self.instance.is_tab_group):
            raise serializers.ValidationError({"is_reserve": "Tabs aren't budgeted, so they can't be a reserve."})
        goal = self._value(attrs, "reserve_goal_cents")
        if goal is None or goal <= 0:
            raise serializers.ValidationError({"reserve_goal_cents": "Give the reserve a goal above zero."})
        account_ids = attrs.get("reserve_account_ids")
        if account_ids is None:
            return
        if len(set(account_ids)) != len(account_ids):
            raise serializers.ValidationError({"reserve_account_ids": "An account is listed twice."})
        allowed = {a.id: a for a in linkable_accounts().filter(id__in=account_ids)}
        for account_id in account_ids:
            if account_id not in allowed:
                raise serializers.ValidationError(
                    {
                        "reserve_account_ids": (
                            "A reserve can only count active accounts outside the budget, "
                            "like investments. Everyday and Savings money is already in the budget."
                        )
                    }
                )
        taken = ReserveAccount.objects.filter(account_id__in=account_ids).select_related("account", "category")
        if self.instance is not None:
            taken = taken.exclude(category=self.instance)
        for link in taken:
            raise serializers.ValidationError(
                {"reserve_account_ids": f"{link.account.name} already counts toward {link.category.name}."}
            )

    def _validate_saving(self, attrs, parent):
        """Money out on a category can count as saving, but not on Income,
        and not on a loan's payment category, whose installments' principal
        counts instead - see openspec/specs/budget-overview."""
        if not attrs.get("counts_as_saving"):
            return
        from .loan_categories import loan_categories

        kind = getattr(self.instance, "budget_kind", Kind.MANUAL)
        if kind == Kind.INCOME or (parent is not None and parent.budget_kind == Kind.INCOME):
            raise serializers.ValidationError({"counts_as_saving": "Income can't count as saving."})
        if self.instance is not None and self.instance.id in loan_categories():
            raise serializers.ValidationError(
                {"counts_as_saving": "The principal of its loans' installments already counts as saving."}
            )

    def _validate_covered_tabs(self, attrs, parent):
        """A tab with covered entries stays a tab - see
        transactions/covered.py and the repayment-tabs spec."""
        instance = self.instance
        if instance is None:
            return
        covered = Transaction.objects.filter(covered_cost__isnull=False)
        if instance.is_tab and not (parent is not None and parent.is_tab_group):
            if covered.filter(category=instance).exists():
                raise serializers.ValidationError(
                    {"parent": "This tab has covered entries. Delete them before moving it out of its tab group."}
                )
        if instance.is_tab_group and not attrs.get("is_tab_group", True):
            if covered.filter(category__parent=instance).exists():
                raise serializers.ValidationError(
                    {"is_tab_group": "Its tabs have covered entries. Delete them before turning this off."}
                )

    def _validate_tab_group(self, attrs, parent):
        is_tab_group = attrs.get("is_tab_group", getattr(self.instance, "is_tab_group", False))
        if not is_tab_group:
            return
        if parent is not None:
            raise serializers.ValidationError(
                {"is_tab_group": "Only a top-level category can be a tab group."}
            )
        if self.instance is not None and not self.instance.is_tab_group:
            count = self.instance.transactions.count()
            if count:
                raise serializers.ValidationError(
                    {
                        "is_tab_group": (
                            f"{count} transaction(s) are assigned to this category itself. "
                            "Reassign them before making it a tab group."
                        )
                    }
                )
