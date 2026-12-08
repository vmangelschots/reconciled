from collections import namedtuple
from datetime import date

from django.test import SimpleTestCase

from .yearly import budgeted_period, prorated_cents, target_counts, values_for_year

Row = namedtuple("Row", "from_year amount_cents due_month due_day")

OCT_2026 = date(2026, 10, 1)


class ProRatingTests(SimpleTestCase):
    def test_starting_in_october(self):
        self.assertEqual(prorated_cents(120000, 2026, OCT_2026), 30000)
        self.assertEqual(prorated_cents(120000, 2027, OCT_2026), 120000)

    def test_starting_in_june(self):
        self.assertEqual(prorated_cents(120000, 2027, date(2027, 6, 1)), 70000)

    def test_rounded_down_to_the_cent(self):
        self.assertEqual(prorated_cents(100000, 2026, date(2026, 11, 1)), 16666)

    def test_no_start_month_counts_in_full(self):
        self.assertEqual(prorated_cents(120000, 2026, None), 120000)

    def test_before_the_start_year(self):
        self.assertIsNone(budgeted_period(2025, OCT_2026))

    def test_budgeted_period(self):
        self.assertEqual(budgeted_period(2026, OCT_2026), (OCT_2026, date(2026, 12, 31)))
        self.assertEqual(budgeted_period(2027, OCT_2026), (date(2027, 1, 1), date(2027, 12, 31)))
        self.assertEqual(budgeted_period(2026, None), (date(2026, 1, 1), date(2026, 12, 31)))


class TargetInStartYearTests(SimpleTestCase):
    def test_due_after_the_start(self):
        self.assertTrue(target_counts(date(2026, 11, 1), OCT_2026))

    def test_due_before_the_start(self):
        self.assertFalse(target_counts(date(2026, 3, 15), OCT_2026))
        self.assertTrue(target_counts(date(2027, 3, 15), OCT_2026))

    def test_due_on_the_start_day(self):
        self.assertTrue(target_counts(date(2026, 10, 1), OCT_2026))


class ValuesForYearTests(SimpleTestCase):
    def test_raise_next_years_budget(self):
        rows = [Row(2026, 120000, None, None), Row(2027, 150000, None, None)]
        self.assertEqual(values_for_year(rows, 2026).amount_cents, 120000)
        self.assertEqual(values_for_year(rows, 2027).amount_cents, 150000)
        self.assertEqual(values_for_year(rows, 2030).amount_cents, 150000)

    def test_moving_a_due_date(self):
        rows = [Row(2026, 40000, 11, 1), Row(2027, 40000, 10, 15)]
        self.assertEqual((values_for_year(rows, 2026).due_month, values_for_year(rows, 2026).due_day), (11, 1))
        self.assertEqual((values_for_year(rows, 2027).due_month, values_for_year(rows, 2027).due_day), (10, 15))

    def test_added_mid_year_counts_the_whole_year(self):
        # A budget first set in 2027 also covers earlier years, so the
        # month it was added never matters.
        rows = [Row(2027, 120000, None, None)]
        self.assertEqual(values_for_year(rows, 2026).amount_cents, 120000)

    def test_no_rows(self):
        self.assertIsNone(values_for_year([], 2026))
