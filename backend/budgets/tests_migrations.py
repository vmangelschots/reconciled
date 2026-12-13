from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class SwitchToEnvelopesTests(TransactionTestCase):
    """Budgets become envelopes - see openspec/specs/envelopes, "Switching over
    to envelopes", and the REMOVED cap requirement in openspec/specs/budgets."""

    before = [("budgets", "0014_envelopes")]
    after = [("budgets", "0015_switch_to_envelopes")]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        apps = executor.loader.project_state(self.before).apps
        Household = apps.get_model("households", "Household")
        Category = apps.get_model("budgets", "Category")
        CategoryLimit = apps.get_model("budgets", "CategoryLimit")
        BudgetSettings = apps.get_model("budgets", "BudgetSettings")
        YearPlan = apps.get_model("budgets", "YearPlan")
        PlanBudget = apps.get_model("budgets", "PlanBudget")

        household = Household.objects.create(name="Home")
        self.household_id = household.pk

        def category(name, parent=None, kind="monthly"):
            return Category.objects.create(household=household, name=name, parent=parent, budget_kind=kind)

        groceries = category("Groceries")
        CategoryLimit.objects.create(category=groceries, limit_cents=80000)
        gifts = category("Gifts")
        food = category("Food")
        CategoryLimit.objects.create(category=food, limit_cents=100000)
        restaurant = category("Restaurant", parent=food)
        CategoryLimit.objects.create(category=restaurant, limit_cents=10000)
        home = category("Home")
        energy = category("Energy", parent=home)
        CategoryLimit.objects.create(category=energy, limit_cents=30000)
        self.ids = {c.name: c.pk for c in (groceries, gifts, food, restaurant, home, energy)}

        BudgetSettings.objects.create(household=household, start_month=date(2026, 10, 1))
        plan = YearPlan.objects.create(household=household, year=2027, kind="draft", name="2027 plan")
        self.plan_ids = {
            "groceries": PlanBudget.objects.create(plan=plan, category=groceries, kind="monthly", default_cents=60000).pk,
            "restaurant": PlanBudget.objects.create(plan=plan, category=restaurant, kind="monthly", default_cents=9000).pk,
        }

    def tearDown(self):
        MigrationExecutor(connection).migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())

    def migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.migrate(target)
        return executor.loader.project_state(target).apps

    def test_kinds_caps_drafts_and_start_month(self):
        apps = self.migrate(self.after)
        Category = apps.get_model("budgets", "Category")
        CategoryLimit = apps.get_model("budgets", "CategoryLimit")
        BudgetSettings = apps.get_model("budgets", "BudgetSettings")
        PlanBudget = apps.get_model("budgets", "PlanBudget")
        kinds = {c.name: c.budget_kind for c in Category.objects.all()}

        self.assertEqual(
            kinds,
            {"Groceries": "top_up", "Gifts": "none", "Food": "top_up", "Restaurant": "none", "Home": "none",
             "Energy": "top_up"},
        )
        self.assertFalse(CategoryLimit.objects.filter(category_id=self.ids["Restaurant"]).exists())
        settings = BudgetSettings.objects.get(household_id=self.household_id)
        self.assertIsNone(settings.start_month)
        self.assertEqual(
            settings.removed_caps,
            [{"category_id": self.ids["Restaurant"], "name": "Restaurant", "parent_name": "Food", "held": "€100.00 a month"}],
        )
        self.assertEqual(PlanBudget.objects.get(pk=self.plan_ids["groceries"]).kind, "top_up")
        self.assertEqual(PlanBudget.objects.get(pk=self.plan_ids["restaurant"]).kind, "none")

    def test_round_trip(self):
        self.migrate(self.after)
        apps = self.migrate([("budgets", "0013_year_plans")])
        Category = apps.get_model("budgets", "Category")
        self.assertEqual(set(Category.objects.values_list("budget_kind", flat=True)), {"monthly"})
        apps = self.migrate(self.after)
        Category = apps.get_model("budgets", "Category")
        self.assertEqual(Category.objects.get(pk=self.ids["Groceries"]).budget_kind, "top_up")
        self.assertEqual(Category.objects.get(pk=self.ids["Gifts"]).budget_kind, "none")


class EveryCategoryAPotTests(SwitchToEnvelopesTests):
    """Every category is a pot - see openspec/specs/envelopes, "Which pot a
    category spends from" and "A parent covers its subcategories or groups
    them". Starts from the same data, migrated through 0015."""

    pots = [("budgets", "0016_every_category_a_pot")]

    def test_kinds_caps_drafts_and_start_month(self):
        """0015 on its own still does what it did."""
        super().test_kinds_caps_drafts_and_start_month()

    def test_no_pot_becomes_no_rule_and_parents_cover(self):
        apps = self.migrate(self.pots)
        Category = apps.get_model("budgets", "Category")
        rows = {c.name: (c.budget_kind, c.covers_subcategories) for c in Category.objects.all()}
        self.assertEqual(
            rows,
            {
                "Groceries": ("top_up", False),
                "Gifts": ("manual", False),
                # A parent with a rule covers; one without groups.
                "Food": ("top_up", True),
                "Restaurant": ("manual", False),
                "Home": ("manual", False),
                "Energy": ("top_up", False),
            },
        )

    def test_round_trip_through_0016(self):
        self.migrate(self.pots)
        apps = self.migrate(self.after)
        Category = apps.get_model("budgets", "Category")
        self.assertEqual(Category.objects.get(pk=self.ids["Gifts"]).budget_kind, "none")
        apps = self.migrate(self.pots)
        Category = apps.get_model("budgets", "Category")
        self.assertEqual(Category.objects.get(pk=self.ids["Gifts"]).budget_kind, "manual")
        self.assertTrue(Category.objects.get(pk=self.ids["Food"]).covers_subcategories)


class BuffersWithoutGoalsOrLinksTests(TransactionTestCase):
    """Reserves become buffers, whose goal is their rule's maximum - see
    openspec/specs/envelopes, "Buffer pots", and the removed "A reserve's
    linked accounts"."""

    before = [("budgets", "0018_fill_rule_conditions")]
    after = [("budgets", "0019_buffers_without_goals_or_links")]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        apps = executor.loader.project_state(self.before).apps
        Household = apps.get_model("households", "Household")
        Category = apps.get_model("budgets", "Category")
        Account = apps.get_model("accounts", "Account")
        ReserveAccount = apps.get_model("budgets", "ReserveAccount")
        household = Household.objects.create(name="Home")

        def category(name, kind, **fields):
            return Category.objects.create(household=household, name=name, budget_kind=kind, **fields)

        buffer = category("Buffer", "save_up", is_reserve=True, reserve_goal_cents=2000000)
        gifts = category("Gifts", "manual", is_reserve=True, reserve_goal_cents=50000)
        category("Spending money", "top_up", condition_reserve=gifts, condition_percent=50)
        category("Hobbies", "add_monthly", condition_reserve=buffer, condition_percent=0)
        bond = Account.objects.create(household=household, name="Bond 2027", account_type="investment", starting_balance_cents=0)
        ReserveAccount.objects.create(category=buffer, account=bond)

    def tearDown(self):
        MigrationExecutor(connection).migrate(MigrationExecutor(connection).loader.graph.leaf_nodes())

    def test_reserves_without_a_maximum_become_ordinary_pots(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.after)
        Category = executor.loader.project_state(self.after).apps.get_model("budgets", "Category")
        by_name = {c.name: c for c in Category.objects.all()}
        self.assertTrue(by_name["Buffer"].is_reserve)
        self.assertFalse(by_name["Gifts"].is_reserve)
        self.assertIsNone(by_name["Spending money"].condition_reserve_id)
        self.assertIsNone(by_name["Spending money"].condition_percent)
        self.assertEqual(by_name["Hobbies"].condition_reserve_id, by_name["Buffer"].id)
