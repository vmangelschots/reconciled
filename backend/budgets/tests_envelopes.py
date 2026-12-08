"""Pot balances, budget money, waiting and To assign - the scenarios of
openspec/specs/envelopes and openspec/specs/yearly-budgets."""

from datetime import date

from households.testing import TestCase

from accounts.models import Account
from transactions.models import Transaction
from transactions.splits import SplitLine, save_split
from transactions.transfers import link_transfer

from budgets.fixtures import make_limit

from .envelopes import budget_money, envelope_month, pot_months, to_assign, to_assign_at, waiting
from .models import Bill, BudgetSettings, Category, PotFill, YearlyBudget

JAN = date(2027, 1, 1)


def m(month, year=2027):
    return date(year, month, 1)


class EnvelopeTestCase(TestCase):
    def setUp(self):
        self.crelan = Account.objects.create(name="Crelan", account_type="checking", starting_balance_cents=0)
        self.groceries = Category.objects.create(name="Groceries")
        make_limit(category=self.groceries, limit_cents=80000)

    def txn(self, cents, on, category=None, account=None, **kwargs):
        return Transaction.objects.create(
            account=account or self.crelan, date=on, amount_cents=cents, payee="x", category=category, **kwargs
        )

    def fill(self, category, month, cents):
        PotFill.objects.update_or_create(category=category, month=month, defaults={"amount_cents": cents})

    def pot(self, category, month, start=JAN):
        return pot_months(month, start)[category.id]


class PotBalanceTests(EnvelopeTestCase):
    def test_groceries_in_january(self):
        self.fill(self.groceries, JAN, 80000)
        self.txn(-61200, date(2027, 1, 14), self.groceries)
        pot = self.pot(self.groceries, JAN)
        self.assertEqual((pot.filled_cents, pot.spent_cents, pot.available_cents), (80000, 61200, 18800))

    def test_left_over_carries_on(self):
        self.fill(self.groceries, JAN, 80000)
        self.txn(-61200, date(2027, 1, 14), self.groceries)
        self.fill(self.groceries, m(2), 61200)
        self.txn(-70000, date(2027, 2, 10), self.groceries)
        pot = self.pot(self.groceries, m(2))
        self.assertEqual((pot.carry_cents, pot.available_cents), (18800, 10000))

    def test_a_refund_goes_back_into_the_pot(self):
        medical = Category.objects.create(name="Medical", budget_kind=Category.BudgetKind.MANUAL)
        self.txn(-12000, date(2027, 1, 3), medical)
        self.txn(9000, date(2027, 1, 7), medical)
        self.assertEqual(self.pot(medical, JAN).spent_cents, 3000)

    def test_clothing_at_new_year(self):
        clothing = Category.objects.create(name="Clothing", budget_kind=Category.BudgetKind.YEARLY)
        YearlyBudget.objects.create(category=clothing, from_year=2027, amount_cents=120000)
        self.fill(clothing, m(12), 30000)
        pot = self.pot(clothing, m(1, 2028))
        self.assertEqual((pot.carry_cents, pot.available_cents), (30000, 30000))

    def test_a_subcategory_spends_from_its_parent(self):
        household = Category.objects.create(
            name="Household", budget_kind=Category.BudgetKind.MANUAL, covers_subcategories=True
        )
        cleaning = Category.objects.create(name="Cleaning", parent=household)
        self.txn(-3000, date(2027, 1, 9), cleaning)
        pot = self.pot(household, JAN)
        self.assertEqual(pot.spent_cents, 3000)
        self.assertEqual(pot.spenders, [cleaning.id])

    def test_starting_in_january_2027(self):
        self.txn(-50000, date(2026, 12, 20), self.groceries)
        self.assertEqual(self.pot(self.groceries, JAN).carry_cents, 0)
        self.assertEqual(self.pot(self.groceries, JAN).available_cents, 0)

    def test_spending_in_any_month_counts(self):
        clothing = Category.objects.create(name="Clothing", budget_kind=Category.BudgetKind.YEARLY)
        YearlyBudget.objects.create(category=clothing, from_year=2027, amount_cents=120000)
        for month in range(1, 7):
            self.fill(clothing, m(month), 10000)
        self.txn(-30000, date(2027, 2, 5), clothing)
        self.txn(-50000, date(2027, 6, 5), clothing)
        self.assertEqual(self.pot(clothing, m(6)).available_cents, -20000)

    def test_a_new_year_keeps_what_is_left(self):
        clothing = Category.objects.create(name="Clothing", budget_kind=Category.BudgetKind.YEARLY)
        YearlyBudget.objects.create(category=clothing, from_year=2027, amount_cents=120000)
        self.fill(clothing, m(12), 40000)
        pot = self.pot(clothing, m(1, 2028))
        self.assertEqual((pot.available_cents, pot.proposal_cents), (40000, 10000))

    def test_proposals_use_the_rule(self):
        self.fill(self.groceries, JAN, 80000)
        self.txn(-61200, date(2027, 1, 14), self.groceries)
        pot = self.pot(self.groceries, m(2))
        self.assertEqual(pot.proposal_cents, 61200)
        self.assertTrue(pot.below_proposal)

    def test_a_pro_rated_yearly_pot(self):
        clothing = Category.objects.create(name="Clothing", budget_kind=Category.BudgetKind.YEARLY)
        YearlyBudget.objects.create(category=clothing, from_year=2026, amount_cents=120000)
        pot = self.pot(clothing, m(10, 2026), start=m(10, 2026))
        self.assertEqual((pot.rule.amount_cents, pot.proposal_cents), (30000, 10000))


class ToAssignTests(EnvelopeTestCase):
    def setUp(self):
        super().setUp()
        self.savings = Account.objects.create(name="Spaarrekening", account_type="savings", starting_balance_cents=1000000)
        self.funds = Account.objects.create(name="Funds", account_type="investment", starting_balance_cents=800000)
        self.txn(240000, date(2026, 12, 1))
        self.salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)

    def test_checking_and_savings(self):
        self.assertEqual(budget_money(), 1240000)

    def test_all_money_starts_in_to_assign(self):
        self.assertEqual(to_assign(JAN), 1240000)

    def test_moving_to_savings_changes_nothing(self):
        before = (to_assign(JAN), waiting(JAN))
        link_transfer(self.txn(-50000, date(2027, 1, 5)), self.savings)
        self.assertEqual((to_assign(JAN), waiting(JAN)), before)

    def test_salary_comes_in(self):
        self.txn(420000, date(2027, 1, 25), self.salary)
        self.assertEqual(to_assign(JAN), 1660000)

    def test_filling_next_month_early(self):
        self.fill(self.groceries, m(1, 2028), 310000)
        self.assertEqual(to_assign(JAN), 1240000 - 310000)
        self.assertEqual(to_assign_at(JAN, m(12)), 1240000)

    def test_into_an_investment_account_without_a_category(self):
        link_transfer(self.txn(-20000, date(2027, 1, 5)), self.funds)
        self.assertEqual(to_assign(JAN), 1220000)

    def test_an_uncategorized_salary(self):
        salary = self.txn(420000, date(2027, 1, 25))
        self.assertEqual((waiting(JAN), to_assign(JAN)), (420000, 1240000))
        salary.category = self.salary
        salary.save()
        self.assertEqual((waiting(JAN), to_assign(JAN)), (0, 1660000))

    def test_a_pot_without_a_rule(self):
        family = Category.objects.create(name="Family")
        gifts = Category.objects.create(name="Gifts", parent=family)
        self.txn(-3500, date(2027, 1, 8), gifts)
        self.assertEqual(to_assign(JAN), 1240000)
        self.assertEqual(self.pot(gifts, JAN).spent_cents, 3500)

    def test_a_subcategory_of_income_is_income(self):
        benefits = Category.objects.create(name="Child benefit", parent=self.salary, budget_kind=Category.BudgetKind.INCOME)
        self.txn(18000, date(2027, 1, 20), benefits)
        self.assertEqual(to_assign(JAN), 1240000 + 18000)

    def test_a_fill_moves_money_out_of_to_assign(self):
        self.fill(self.groceries, JAN, 80000)
        self.txn(-30000, date(2027, 1, 8), self.groceries)
        self.assertEqual(to_assign(JAN), 1240000 - 80000)

    def test_a_split_counts_through_its_parts(self):
        txn = self.txn(-6000, date(2027, 1, 9))
        save_split(txn, [SplitLine(-4000, category=self.groceries), SplitLine(-2000, category=None)])
        self.assertEqual(waiting(JAN), -2000)
        self.assertEqual(self.pot(self.groceries, JAN).spent_cents, 4000)

    def test_money_and_pots_add_up(self):
        self.fill(self.groceries, JAN, 80000)
        self.txn(-61200, date(2027, 1, 14), self.groceries)
        self.txn(420000, date(2027, 1, 25))
        pots = sum(p.available_cents for p in pot_months(JAN, JAN).values())
        self.assertEqual(budget_money(), pots + to_assign(JAN) + waiting(JAN))


class TabsTests(EnvelopeTestCase):
    """See "Tabs count as budget money": a tab is a small account in the
    budget money."""

    def setUp(self):
        super().setUp()
        from transactions import covered

        self.covered = covered
        self.txn(240000, date(2026, 12, 1))
        tabs = Category.objects.create(name="Tabs", is_tab_group=True)
        self.jan = Category.objects.create(name="Jan", parent=tabs)
        self.sarah = Category.objects.create(name="Sarah", parent=tabs)
        self.gifts = Category.objects.create(name="Gifts")
        self.takeaway = Category.objects.create(name="Takeaway")

    def assert_adds_up(self):
        pots = sum(p.available_cents for p in pot_months(JAN, JAN).values())
        self.assertEqual(budget_money(), pots + to_assign(JAN) + waiting(JAN))

    def test_lending_to_jan(self):
        self.txn(-3000, date(2027, 1, 9), self.jan)
        self.assertEqual(budget_money(), 240000)
        self.assertEqual(to_assign(JAN), 240000)
        self.assert_adds_up()

    def test_jan_pays_back(self):
        self.txn(-3000, date(2027, 1, 9), self.jan)
        self.txn(3000, date(2027, 1, 20), self.jan)
        self.assertEqual(to_assign(JAN), 240000)

    def test_sarah_paid_for_takeout(self):
        self.covered.create(
            self.sarah,
            self.covered.CoveredInput(date=date(2027, 1, 11), payee="Sushi Palace", amount_cents=1500, category=self.takeaway),
        )
        self.assertEqual(self.pot(self.takeaway, JAN).spent_cents, 1500)
        self.assertEqual(budget_money(), 240000 - 1500)
        self.assertEqual(to_assign(JAN), 240000)
        self.assert_adds_up()

    def test_repaying_sarah(self):
        self.covered.create(
            self.sarah,
            self.covered.CoveredInput(date=date(2027, 1, 11), payee="Sushi Palace", amount_cents=1500, category=self.takeaway),
        )
        self.txn(-1500, date(2027, 1, 15), self.sarah)
        self.assertEqual(to_assign(JAN), 240000)
        self.assertEqual(budget_money(), 240000 - 1500)

    def test_never_paid_back(self):
        lent = self.txn(-3000, date(2027, 1, 9), self.jan)
        lent.category = self.gifts
        lent.save()
        self.assertEqual(self.pot(self.gifts, JAN).spent_cents, 3000)
        self.assertEqual(budget_money(), 240000 - 3000)
        self.assert_adds_up()

    def test_tab_money_at_a_date(self):
        self.txn(-3000, date(2027, 1, 9), self.jan)
        self.assertEqual(to_assign_at(JAN, JAN), to_assign(JAN))
        self.assertEqual(budget_money(date(2027, 1, 8)), 240000)

    def test_the_headline_gives_the_tabs_net(self):
        self.txn(-4500, date(2027, 1, 9), self.jan)
        self.covered.create(
            self.sarah,
            self.covered.CoveredInput(date=date(2027, 1, 11), payee="Sushi", amount_cents=1500, category=self.takeaway),
        )
        settings = BudgetSettings.load()
        settings.start_month = JAN
        settings.save()
        self.assertEqual(envelope_month(JAN, date(2027, 1, 20))["headline"]["tabs_cents"], 3000)


class EnvelopeMonthTestCase(EnvelopeTestCase):
    """Envelopes start in January 2027 with 1,000.00 in Crelan."""

    def setUp(self):
        super().setUp()
        settings = BudgetSettings.load()
        settings.start_month = JAN
        settings.save()
        self.txn(100000, date(2026, 12, 1))
        self.medical = Category.objects.create(name="Medical")
        make_limit(category=self.medical, limit_cents=15000)
        Category.objects.filter(pk=self.medical.pk).update(budget_kind=Category.BudgetKind.ADD_MONTHLY)

    def month(self, month, today):
        return envelope_month(month, today)


class ShortfallTests(EnvelopeMonthTestCase):
    def test_two_parts(self):
        self.fill(self.groceries, JAN, 120000)
        self.fill(self.medical, JAN, 0)
        self.txn(-12000, date(2027, 1, 5), self.medical)
        # Money 880, pots 1,200 and -120: To assign is -200 and Medical -120.
        self.assertEqual(self.month(JAN, date(2027, 1, 20))["headline"]["shortfall_cents"], 32000)

    def test_nothing_short(self):
        self.fill(self.groceries, JAN, 50000)
        self.assertEqual(self.month(JAN, date(2027, 1, 20))["headline"]["shortfall_cents"], 0)

    def test_short_at_two_month_ends(self):
        self.fill(self.groceries, m(2), 118000)
        self.fill(self.groceries, m(3), 7000)
        self.fill(self.groceries, m(4), 6000)
        attention = self.month(m(4), date(2027, 4, 10))["attention"]
        self.assertEqual(attention["shortfall"], {"amount_cents": 31000, "months": 2})

    def test_bridged_in_time(self):
        self.fill(self.groceries, m(3), 120000)
        self.assertIsNone(self.month(m(4), date(2027, 4, 10))["attention"]["shortfall"])

    def test_not_before_the_start(self):
        self.fill(self.groceries, JAN, 200000)
        self.assertIsNone(self.month(m(2), date(2027, 2, 10))["attention"]["shortfall"])


class AttentionTests(EnvelopeMonthTestCase):
    def test_two_pots_below_zero(self):
        self.txn(-5000, date(2027, 1, 5), self.groceries)
        self.txn(-12000, date(2027, 1, 6), self.medical)
        below = self.month(JAN, date(2027, 1, 20))["attention"]["below_zero"]
        self.assertEqual([(i["category_name"], i["below_cents"]) for i in below], [("Medical", 12000), ("Groceries", 5000)])

    def test_a_past_month(self):
        self.fill(self.groceries, m(9), 2000)
        self.txn(-3000, date(2027, 9, 6), self.medical)
        below = self.month(m(9), date(2027, 10, 20))["attention"]["below_zero"]
        self.assertEqual([(i["category_name"], i["below_cents"]) for i in below], [("Medical", 3000)])

    def by_date(self, name, amount, due_month, due_day, held):
        pot = Category.objects.create(name=name, budget_kind=Category.BudgetKind.TARGET)
        YearlyBudget.objects.create(
            category=pot, from_year=2027, amount_cents=amount, due_month=due_month, due_day=due_day
        )
        self.fill(pot, m(10), held)
        return pot

    def test_property_tax(self):
        self.by_date("Property tax", 40000, 11, 1, 32000)
        items = self.month(m(10), date(2027, 10, 24))["attention"]["by_date"]
        self.assertEqual([(i["category_name"], i["short_cents"], i["days"]) for i in items], [("Property tax", 8000, 8)])

    def test_far_off(self):
        self.by_date("Car tax", 25000, 3, 15, 10000)
        self.assertEqual(self.month(m(10), date(2027, 10, 24))["attention"]["by_date"], [])


class VerdictTests(EnvelopeMonthTestCase):
    def test_pots_to_fill(self):
        clothing = Category.objects.create(name="Clothing", budget_kind=Category.BudgetKind.YEARLY)
        YearlyBudget.objects.create(category=clothing, from_year=2027, amount_cents=120000)
        verdict = self.month(JAN, date(2027, 1, 5))["headline"]["verdict"]
        self.assertEqual(verdict, {"kind": "open", "to_fill": 3, "below_zero": 0})

    def test_everything_filled(self):
        self.fill(self.groceries, JAN, 80000)
        self.fill(self.medical, JAN, 15000)
        headline = self.month(JAN, date(2027, 1, 5))["headline"]
        self.assertEqual(headline["verdict"], {"kind": "open", "to_fill": 0, "below_zero": 0})
        self.assertEqual(headline["fill_all_cents"], 0)

    def test_a_pot_below_zero(self):
        self.fill(self.groceries, JAN, 80000)
        self.fill(self.medical, JAN, 15000)
        self.txn(-27000, date(2027, 1, 4), self.medical)
        self.assertEqual(self.month(JAN, date(2027, 1, 5))["headline"]["verdict"]["below_zero"], 1)

    def test_a_finished_month(self):
        self.fill(self.groceries, JAN, 115000)
        month = self.month(JAN, date(2027, 2, 5))
        self.assertEqual(month["headline"]["verdict"], {"kind": "ended", "short_cents": 15000})
        self.assertFalse(any(p["below_proposal"] for p in month["pots"]))

    def test_fill_all_amount(self):
        self.fill(self.medical, JAN, 20000)
        self.assertEqual(self.month(JAN, date(2027, 1, 5))["headline"]["fill_all_cents"], 80000)

    def test_before_the_start(self):
        self.assertEqual(self.month(m(12, 2026), date(2027, 1, 5)), {"month": m(12, 2026), "start_month": JAN, "started": False})


class MonthRowsTests(EnvelopeMonthTestCase):
    def test_a_bills_pot_carries_its_bills(self):
        streaming = Category.objects.create(name="Streaming", budget_kind=Category.BudgetKind.BILLS)
        Bill.objects.create(category=streaming, name="Netflix", day=5, amount_cents=1799, from_month=JAN)
        row = next(p for p in self.month(JAN, date(2027, 1, 20))["pots"] if p["category_name"] == "Streaming")
        self.assertEqual((row["proposal_cents"], row["bills"][0]["name"]), (1799, "Netflix"))

    def test_income_rows_groups_and_spenders(self):
        family = Category.objects.create(name="Family")
        Category.objects.create(name="Gifts", parent=family)
        self.groceries.covers_subcategories = True
        self.groceries.save()
        Category.objects.create(name="Cleaning", parent=self.groceries)
        salary = Category.objects.create(name="Salary", budget_kind=Category.BudgetKind.INCOME)
        self.txn(420000, date(2027, 1, 15), salary)
        month = self.month(JAN, date(2027, 1, 20))
        self.assertEqual([(c["category_name"], c["in_cents"]) for c in month["income"]], [("Salary", 420000)])
        pots = {p["category_name"]: p for p in month["pots"]}
        self.assertTrue({"Family", "Gifts", "Groceries"} <= set(pots))
        self.assertNotIn("Salary", pots)
        self.assertTrue(pots["Family"]["groups"])
        self.assertFalse(pots["Groceries"]["groups"])
        self.assertEqual([s["category_name"] for s in pots["Groceries"]["spenders"]], ["Cleaning"])
