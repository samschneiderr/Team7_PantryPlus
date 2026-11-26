import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import pantry_db
from models.pantry_item import PantryItem
from sort_items import sort_items, get_items_sorted_by_expiration


def make_item(item_id, name, quantity, expiration_date):
    return PantryItem(id=item_id, name=name, quantity=quantity, unit="unit",
                      expiration_date=expiration_date, category="Test")


class TestSortItems(unittest.TestCase):
    def setUp(self):
        self.items = [
            make_item(1, "bananas", 3, date(2026, 12, 5)),
            make_item(2, "Salt", 1, None),
            make_item(3, "Apples", 6, date(2026, 12, 1)),
            make_item(4, "milk", 2, date(2026, 12, 10)),
        ]

    def names(self, items):
        return [item.name for item in items]

    def test_expiration_soonest_first_with_no_date_last(self):
        result = sort_items(self.items, "expiration")
        self.assertEqual(self.names(result), ["Apples", "bananas", "milk", "Salt"])

    def test_expiration_latest_first_still_puts_no_date_last(self):
        result = sort_items(self.items, "expiration", descending=True)
        self.assertEqual(self.names(result), ["milk", "bananas", "Apples", "Salt"])

    def test_name_ignores_case(self):
        result = sort_items(self.items, "name")
        self.assertEqual(self.names(result), ["Apples", "bananas", "milk", "Salt"])

    def test_name_descending(self):
        result = sort_items(self.items, "name", descending=True)
        self.assertEqual(self.names(result), ["Salt", "milk", "bananas", "Apples"])

    def test_quantity_low_to_high(self):
        result = sort_items(self.items, "quantity")
        self.assertEqual([item.quantity for item in result], [1, 2, 3, 6])

    def test_quantity_high_to_low(self):
        result = sort_items(self.items, "quantity", descending=True)
        self.assertEqual([item.quantity for item in result], [6, 3, 2, 1])

    def test_invalid_sort_option(self):
        with self.assertRaises(ValueError):
            sort_items(self.items, "color")

    def test_empty_list(self):
        self.assertEqual(sort_items([], "expiration"), [])


class TestSortedFromDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = pantry_db.DB_PATH
        pantry_db.DB_PATH = os.path.join(self.tmp_dir.name, "test_pantry.db")
        pantry_db.init_db()

    def tearDown(self):
        pantry_db.DB_PATH = self.original_db_path
        self.tmp_dir.cleanup()

    def test_only_returns_this_users_items_sorted(self):
        pantry_db.add_item("Later", 1, "unit", date(2026, 12, 20), "Test", user_id=1)
        pantry_db.add_item("Sooner", 1, "unit", date(2026, 12, 2), "Test", user_id=1)
        pantry_db.add_item("No Date", 1, "unit", None, "Test", user_id=1)
        pantry_db.add_item("Other User", 1, "unit", date(2026, 12, 1), "Test", user_id=2)

        result = get_items_sorted_by_expiration(user_id=1)
        self.assertEqual([item.name for item in result], ["Sooner", "Later", "No Date"])


if __name__ == "__main__":
    unittest.main()
