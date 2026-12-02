from datetime import date

from django.test import SimpleTestCase

from . import format as fmt


class FormatTests(SimpleTestCase):
    def test_money(self):
        self.assertEqual(fmt.money(-4250), "-42.50 EUR")
        self.assertEqual(fmt.money(240000), "2400.00 EUR")
        self.assertEqual(fmt.money(-5), "-0.05 EUR")
        self.assertEqual(fmt.money(0), "0.00 EUR")
        self.assertIsNone(fmt.money(None))

    def test_dates_and_months(self):
        self.assertEqual(fmt.day(date(2026, 11, 19)), "2026-11-19")
        self.assertEqual(fmt.month(date(2026, 11, 1)), "2026-11")
        self.assertEqual(fmt.parse_month("2026-11"), date(2026, 11, 1))
        for bad in ["2026-13", "2026-1", "nov", "", None, "2026-11-01"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fmt.parse_month(bad)
        self.assertEqual(fmt.parse_day("2026-11-19"), date(2026, 11, 19))
        with self.assertRaises(ValueError):
            fmt.parse_day("19/11/2026")

    def test_amounts(self):
        self.assertEqual(fmt.parse_amount("-42.50"), -4250)
        self.assertEqual(fmt.parse_amount("10"), 1000)
        self.assertEqual(fmt.parse_amount("-42.50 EUR"), -4250)
        for bad in ["lots", "NaN", "inf"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fmt.parse_amount(bad)


class RegistryTests(SimpleTestCase):
    """Argument kinds and hints that the write tools need."""

    def test_max_items(self):
        from .registry import Arg

        arg = Arg("ids", "integer_list", "Ids.", max_items=2)
        self.assertEqual(arg.schema()["maxItems"], 2)
        self.assertEqual(arg.parse([1, 2]), [1, 2])
        with self.assertRaisesMessage(ValueError, "at most 2"):
            arg.parse([1, 2, 3])

    def test_parts(self):
        from .registry import Arg

        arg = Arg("parts", "parts", "Parts.")
        self.assertEqual(arg.schema()["items"]["required"], ["amount"])
        self.assertEqual(
            arg.parse([{"amount": "-60.00", "category_id": 3}, {"amount": "-25 EUR", "notes": "soap"}]),
            [
                {"amount": -6000, "category_id": 3, "transfer_account_id": None, "notes": ""},
                {"amount": -2500, "category_id": None, "transfer_account_id": None, "notes": "soap"},
            ],
        )
        for value, message in [
            ("nope", "must be a list of parts"),
            ([{"category_id": 3}], "[0].amount is required"),
            ([{"amount": "-1"}, {"amount": "lots"}], "[1].amount must be an amount"),
            ([{"amount": "-1", "category_id": "3"}], "[0].category_id must be a whole number"),
            ([{"amount": "-1", "colour": "red"}], "[0] has an unknown field 'colour'"),
            ([3], "[0] must be an object"),
        ]:
            with self.subTest(value=value), self.assertRaisesMessage(ValueError, message):
                arg.parse(value)

    def test_part_errors_read_as_parts_index(self):
        from .registry import Arg, Tool, ToolError

        tool = Tool("t", "T", "T.", lambda parts: parts, [Arg("parts", "parts", "Parts.")])
        with self.assertRaisesMessage(ToolError, "parts[0].amount is required."):
            tool.parse({"parts": [{}]})

    def test_hints(self):
        from .registry import Tool

        reader = Tool("r", "R", "R.", None)
        self.assertEqual(reader.annotations(), {"title": "R", "readOnlyHint": True, "openWorldHint": False})
        writer = Tool("w", "W", "W.", None, writes=True, destructive=True, idempotent=True)
        hints = writer.annotations()
        self.assertFalse(hints["readOnlyHint"])
        self.assertTrue(hints["destructiveHint"])
        self.assertTrue(hints["idempotentHint"])

    def test_every_reading_tool_is_marked_read_only(self):
        from . import tools  # noqa: F401 - registers the tools
        from .registry import TOOLS

        for tool in TOOLS.values():
            with self.subTest(tool=tool.name):
                self.assertEqual(tool.annotations()["readOnlyHint"], not tool.writes)
