import unittest

from app.store import Inventory, ValidationError, is_low_stock, validate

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


class LowStockTest(unittest.TestCase):
    def test_threshold(self):
        self.assertTrue(is_low_stock(49))
        self.assertFalse(is_low_stock(50))
        self.assertTrue(is_low_stock(0))

    def test_low_stock_is_not_accepted_as_input(self):
        with self.assertRaises(ValidationError) as ctx:
            validate(dict(GOOD, low_stock=False))
        self.assertEqual(str(ctx.exception), "unknown fields: low_stock")


if __name__ == "__main__":
    unittest.main()
