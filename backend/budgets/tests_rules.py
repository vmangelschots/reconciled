"""Fill rule proposals - the scenarios of openspec/specs/fill-rules."""

from datetime import date

from django.test import SimpleTestCase

from .rules import Rule, months_to_due, proposal, summary


def m(month, year=2027):
    return date(year, month, 1)


class ProposalTests(SimpleTestCase):
    def test_scenarios(self):
        groceries = Rule("top_up", amount_cents=80000)
        medical = Rule("add_monthly", amount_cents=15000)
        clothing = Rule("yearly", amount_cents=120000)
        property_tax = Rule("target", amount_cents=40000, due_month=11, due_day=1)
        electricity = Rule("save_up", amount_cents=30000, cap_cents=160000)
        cases = [
            # name, rule, month, carry, filled before in the year, expected
            ("The rule decides: Groceries", groceries, m(1), 0, 0, 80000),
            ("The rule decides: Medical", medical, m(1), 0, 0, 15000),
            ("Something left over", groceries, m(2), 18800, 0, 61200),
            ("Overspent last month", groceries, m(2), -5000, 0, 85000),
            ("Already full", groceries, m(2), 90000, 0, 0),
            ("Medical", medical, m(2), -12000, 0, 15000),
            ("Even through the year", clothing, m(1), 0, 0, 10000),
            ("Catching up after a move", clothing, m(7), 0, 40000, 13334),
            ("Filled ahead", clothing, m(11), 0, 120000, 0),
            ("Property tax in July", property_tax, m(7), 10000, 0, 6000),
            ("After it was paid", property_tax, m(12), 0, 0, 3334),
            ("Enough in the pot", property_tax, m(7), 45000, 0, 0),
            ("Saving for electricity", electricity, m(6), 90000, 0, 30000),
            ("Nearly there", electricity, m(6), 145000, 0, 15000),
            ("Paid out and saving again", electricity, m(7), 15000, 0, 30000),
            ("Streaming", Rule("bills", payments_cents=4097), m(2), 0, 0, 4097),
            ("The mortgage", Rule("bills", payments_cents=115000), m(2), 0, 0, 115000),
            ("December groceries", Rule("top_up", amount_cents=100000), m(12), 10000, 0, 90000),
            ("Bills already covered", Rule("bills", payments_cents=4097), m(2), 5000, 0, 0),
        ]
        for name, rule, month, carry, filled, expected in cases:
            with self.subTest(name):
                self.assertEqual(proposal(rule, month, carry, filled), expected)

    def test_no_proposal(self):
        for rule in (Rule("income"), Rule("top_up"), Rule("yearly")):
            with self.subTest(rule.kind):
                self.assertIsNone(proposal(rule, m(3)))

    def test_no_rule(self):
        cases = [
            # (carry, spent, expected) - "A pot for a project", "Covering what
            # was spent", "Partly covered by what was left", carried below zero.
            (50000, 0, 0),
            (0, 3500, 3500),
            (2000, 3500, 1500),
            (-3500, 0, 3500),
        ]
        for carry, spent, expected in cases:
            with self.subTest(carry=carry, spent=spent):
                self.assertEqual(proposal(Rule("manual"), m(2), carry, 0, spent), expected)

    def test_the_last_month_takes_the_rest(self):
        clothing = Rule("yearly", amount_cents=100000)
        filled = 0
        for month in range(1, 13):
            filled += proposal(clothing, m(month), 0, filled)
        self.assertEqual(filled, 100000)

    def test_months_to_due(self):
        self.assertEqual(months_to_due(m(7), 11), 5)
        self.assertEqual(months_to_due(m(11), 11), 1)
        self.assertEqual(months_to_due(m(12), 11), 12)


class SummaryTests(SimpleTestCase):
    def test_captions(self):
        self.assertEqual(summary(Rule("top_up", amount_cents=80000)), "Top up to €800.00")
        self.assertEqual(summary(Rule("add_monthly", amount_cents=15000)), "Add €150.00 each month")
        self.assertEqual(
            summary(Rule("save_up", amount_cents=30000, cap_cents=160000)), "Save €300.00 a month up to €1,600.00"
        )
        self.assertEqual(summary(Rule("yearly", amount_cents=120000)), "€1,200.00 a year")
        self.assertEqual(summary(Rule("target", amount_cents=40000, due_month=11, due_day=1)), "€400.00 by 1 Nov")
        self.assertEqual(summary(Rule("manual")), "No rule")
