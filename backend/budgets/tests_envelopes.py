"""Pot balances, budget money, waiting and To assign - the scenarios of
openspec/specs/envelopes and openspec/specs/yearly-budgets."""

from datetime import date

from households.testing import TestCase

from accounts.models import Account
from transactions.models import Transaction
from transactions.splits import SplitLine, save_split
from transactions.transfers import link_transfer

from budgets.fixtures import make_limit

from .envelopes import budget_money, pot_months, to_assign, to_assign_at, waiting
from .models import Category, PotFill, YearlyBudget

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
        household = Category.objects.create(name="Household", budget_kind=Category.BudgetKind.MANUAL)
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
        self.salary = Category.objects.create(name="Salary")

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

    def test_no_pot_anywhere(self):
        family = Category.objects.create(name="Family")
        gifts = Category.objects.create(name="Gifts", parent=family)
        self.txn(-3500, date(2027, 1, 8), gifts)
        self.assertEqual(to_assign(JAN), 1240000 - 3500)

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
