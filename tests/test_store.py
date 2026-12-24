import unittest

from app.store import Inventory, ValidationError, validate

GOOD = {"sku": "BOLT-M6", "name": "Hex bolt", "quantity": 3, "notes": "x"}


class ValidateTest(unittest.TestCase):
    def test_good_item(self):
        self.assertEqual(validate(GOOD), GOOD)

    def test_notes_default_empty_and_name_trimmed(self):
        item = validate({"sku": "A1", "name": "  Washer ", "quantity": 0})
        self.assertEqual(item, {"sku": "A1", "name": "Washer", "quantity": 0, "notes": ""})

    def test_rejects(self):
        cases = [
            [],
            dict(GOOD, colour="red"),
            dict(GOOD, sku="bolt"),
            dict(GOOD, sku="-A"),
            dict(GOOD, sku="A" * 33),
            dict(GOOD, name=" "),
            dict(GOOD, name="n" * 101),
            dict(GOOD, quantity=-1),
            dict(GOOD, quantity=1.5),
            dict(GOOD, quantity="3"),
            dict(GOOD, notes=None),
            dict(GOOD, notes="n" * 2001),
        ]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaises(ValidationError):
                    validate(case)

    def test_rejects_line_break_inside_name(self):
        for name in ["a\nb", "a\rb", "a\r\nb"]:
            with self.subTest(name=name):
                with self.assertRaises(ValidationError) as ctx:
                    validate(dict(GOOD, name=name))
                self.assertEqual(str(ctx.exception), "name must be a single line")

    def test_line_breaks_at_name_ends_are_trimmed(self):
        item = validate(dict(GOOD, name="\nwidget\r\n"))
        self.assertEqual(item["name"], "widget")

    def test_multiline_notes_accepted(self):
        item = validate(dict(GOOD, notes="a\nb\r\nc"))
        self.assertEqual(item["notes"], "a\nb\r\nc")


class InventoryTest(unittest.TestCase):
    def test_put_get_list(self):
        inv = Inventory()
        item, created = inv.put(GOOD)
        self.assertTrue(created)
        self.assertEqual(inv.get("BOLT-M6"), GOOD)
        _, created = inv.put(dict(GOOD, quantity=4))
        self.assertFalse(created)
        inv.put({"sku": "A1", "name": "Washer", "quantity": 1})
        self.assertEqual([i["sku"] for i in inv.list()], ["A1", "BOLT-M6"])
        self.assertIsNone(inv.get("NOPE"))

    def test_returned_items_are_copies(self):
        inv = Inventory([GOOD])
        inv.get("BOLT-M6")["quantity"] = 99
        inv.list()[0]["quantity"] = 99
        self.assertEqual(inv.get("BOLT-M6")["quantity"], 3)


if __name__ == "__main__":
    unittest.main()
