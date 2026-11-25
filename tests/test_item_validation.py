"""Tests for server-side validation of new pantry items (POST /api/items).
Run from the project root:
    python3 -m unittest discover tests
"""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date, timedelta
from http.server import HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from item_validation import MAX_NAME_LENGTH, MAX_QUANTITY, validate_new_item

TODAY = date(2026, 11, 24)


def valid(**overrides):
    data = {"name": "Milk", "quantity": 2, "unit": "carton", "category": "Dairy", "expiration_date": "2026-12-01"}
    data.update(overrides)
    return data


class TestValidateNewItem(unittest.TestCase):
    def check_error(self, data, expected_text):
        item, error = validate_new_item(data, today=TODAY)
        self.assertIsNone(item)
        self.assertIn(expected_text, error)

    # --- name ---
    def test_blank_name_rejected(self):
        self.check_error(valid(name=""), "Name is required")

    def test_whitespace_name_rejected(self):
        self.check_error(valid(name="   "), "Name is required")

    def test_missing_name_rejected(self):
        data = valid()
        del data["name"]
        self.check_error(data, "Name is required")

    def test_non_text_name_rejected(self):
        self.check_error(valid(name=123), "Name is required")

    def test_name_at_limit_accepted(self):
        item, error = validate_new_item(valid(name="a" * MAX_NAME_LENGTH), today=TODAY)
        self.assertIsNone(error)

    def test_name_over_limit_rejected(self):
        self.check_error(valid(name="a" * (MAX_NAME_LENGTH + 1)), "60 characters")

    def test_name_is_trimmed(self):
        item, error = validate_new_item(valid(name="  Milk  "), today=TODAY)
        self.assertEqual(item["name"], "Milk")

    # --- quantity ---
    def test_zero_quantity_rejected(self):
        self.check_error(valid(quantity=0), "above 0")

    def test_negative_quantity_rejected(self):
        self.check_error(valid(quantity=-1), "above 0")

    def test_text_quantity_rejected(self):
        self.check_error(valid(quantity="abc"), "must be a number")

    def test_missing_quantity_rejected(self):
        data = valid()
        del data["quantity"]
        self.check_error(data, "Quantity is required")

    def test_boolean_quantity_rejected(self):
        self.check_error(valid(quantity=True), "must be a number")

    def test_nan_quantity_rejected(self):
        self.check_error(valid(quantity=float("nan")), "must be a number")

    def test_quantity_over_limit_rejected(self):
        self.check_error(valid(quantity=MAX_QUANTITY + 1), "9999 or less")

    def test_decimal_quantity_accepted(self):
        item, error = validate_new_item(valid(quantity=2.5), today=TODAY)
        self.assertIsNone(error)
        self.assertEqual(item["quantity"], 2.5)

    def test_numeric_string_quantity_accepted(self):
        item, error = validate_new_item(valid(quantity="3"), today=TODAY)
        self.assertEqual(item["quantity"], 3.0)

    # --- expiration date ---
    def test_past_date_rejected(self):
        self.check_error(valid(expiration_date="2026-11-23"), "in the past")

    def test_today_accepted(self):
        item, error = validate_new_item(valid(expiration_date="2026-11-24"), today=TODAY)
        self.assertIsNone(error)

    def test_future_date_accepted(self):
        item, error = validate_new_item(valid(expiration_date="2027-01-15"), today=TODAY)
        self.assertEqual(item["expiration_date"], date(2027, 1, 15))

    def test_no_date_accepted(self):
        for value in (None, ""):
            item, error = validate_new_item(valid(expiration_date=value), today=TODAY)
            self.assertIsNone(error)
            self.assertIsNone(item["expiration_date"])

    def test_bad_date_format_rejected(self):
        self.check_error(valid(expiration_date="12/01/2026"), "YYYY-MM-DD")

    def test_impossible_date_rejected(self):
        self.check_error(valid(expiration_date="2026-02-31"), "YYYY-MM-DD")

    # --- unit, category, body ---
    def test_unit_and_category_optional(self):
        data = {"name": "Salt", "quantity": 1}
        item, error = validate_new_item(data, today=TODAY)
        self.assertIsNone(error)
        self.assertEqual((item["unit"], item["category"]), ("", ""))

    def test_non_text_unit_rejected(self):
        self.check_error(valid(unit=5), "Unit must be text")

    def test_body_must_be_an_object(self):
        self.check_error(["not", "an", "object"], "JSON object")


class TestAddItemEndpoint(unittest.TestCase):
    """Sends real requests to the request handler against a throwaway database."""

    @classmethod
    def setUpClass(cls):
        import app
        from db import pantry_db, activity_db

        cls.tmp = tempfile.TemporaryDirectory()
        cls.originals = (pantry_db.DB_PATH, activity_db.DB_PATH)
        pantry_db.DB_PATH = os.path.join(cls.tmp.name, "pantry.db")
        activity_db.DB_PATH = os.path.join(cls.tmp.name, "activity.db")
        pantry_db.init_db()
        activity_db.init_activity_db()

        cls.server = HTTPServer(("localhost", 0), app.PantryRequestHandler)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        from db import pantry_db, activity_db
        cls.server.shutdown()
        cls.server.server_close()
        pantry_db.DB_PATH, activity_db.DB_PATH = cls.originals
        cls.tmp.cleanup()

    def post_item(self, **overrides):
        data = valid(user_id=1, expiration_date=(date.today() + timedelta(days=5)).isoformat())
        data.update(overrides)
        req = urllib.request.Request(
            f"http://localhost:{self.port}/api/items",
            data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def get_items(self):
        with urllib.request.urlopen(f"http://localhost:{self.port}/api/items?user_id=1") as response:
            return json.loads(response.read())

    def test_invalid_requests_return_400_and_save_nothing(self):
        before = len(self.get_items())
        for bad in ({"name": "  "}, {"quantity": 0}, {"quantity": "abc"},
                    {"expiration_date": "2000-01-01"}, {"expiration_date": "nope"}):
            status, body = self.post_item(**bad)
            self.assertEqual(status, 400, bad)
            self.assertIn("error", body)
        self.assertEqual(len(self.get_items()), before)

    def test_missing_user_id_returns_400(self):
        status, body = self.post_item(user_id=None)
        self.assertEqual(status, 400)
        self.assertIn("user_id", body["error"])

    def test_valid_item_is_saved_and_listed(self):
        status, body = self.post_item(name="  Yogurt  ")
        self.assertEqual(status, 201)
        names = [item["name"] for item in self.get_items()]
        self.assertIn("Yogurt", names)


if __name__ == "__main__":
    unittest.main()