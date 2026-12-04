"""Serves pantry data and user accounts as JSON for the frontend."""
import json
from datetime import date
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, HTTPServer
from db.pantry_db import init_db, get_items_for_user, get_item, add_item, mark_item_used, mark_item_discarded, update_item, reduce_quantity
from db.users_db import init_users_db, create_user, get_user_by_email, update_user, verify_password, reset_password
from db.activity_db import init_activity_db, log_activity, get_activity_for_user
from scan_to_add import lookup_barcode_online
from db.shopping_db import init_shopping_db, get_shopping_list, add_to_shopping_list, remove_from_shopping_list, get_frequently_wasted_items
from item_validation import validate_new_item
from expiration_estimate import estimate_expiration_date

PORT = 5001


def get_items_formatted(user_id):
    """Return this user's pantry items as dicts with days left until expiration."""
    today = date.today()
    return [{
        "id": item.id,
        "name": item.name,
        "quantity": item.quantity,
        "unit": item.unit,
        "category": item.category,
        "status": item.status,
        "expiration_date": item.expiration_date.isoformat() if item.expiration_date else None,
        "days_left": (item.expiration_date - today).days if item.expiration_date else None,
    } for item in get_items_for_user(user_id)]


class PantryRequestHandler(BaseHTTPRequestHandler):
    """Handles API requests for pantry items and user accounts."""

    def _send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        return json.loads(raw) if raw else {}

    def do_GET(self):
        """Handle GET /api/items, /api/activity, and /api/shopping-list."""
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if parsed.path == "/api/items":
            user_id_str = params.get("user_id", [None])[0]
            if not user_id_str:
                self._send_json(400, {"error": "user_id is required"})
                return
            try:
                user_id = int(user_id_str)
            except ValueError:
                self._send_json(400, {"error": "Invalid user_id"})
                return
            self._send_json(200, get_items_formatted(user_id))

        elif parsed.path == "/api/activity":
            user_id_str = params.get("user_id", [None])[0]
            if not user_id_str:
                self._send_json(400, {"error": "user_id is required"})
                return
            try:
                user_id = int(user_id_str)
            except ValueError:
                self._send_json(400, {"error": "Invalid user_id"})
                return
            self._send_json(200, get_activity_for_user(user_id))

        elif parsed.path == "/api/shopping-list":
            user_id_str = params.get("user_id", [None])[0]
            if not user_id_str:
                self._send_json(400, {"error": "user_id is required"})
                return
            try:
                user_id = int(user_id_str)
            except ValueError:
                self._send_json(400, {"error": "Invalid user_id"})
                return
            self._send_json(200, get_shopping_list(user_id))

        else:
            self.send_error(404)

    def do_POST(self):
        """Handle all POST endpoints."""
        parsed = urlparse(self.path)

        if parsed.path == "/api/items":
            data = self._read_json_body()
            user_id = data.get("user_id") if isinstance(data, dict) else None

            if not user_id:
                self._send_json(400, {"error": "user_id is required"})
                return

            item, error = validate_new_item(data)
            if error:
                self._send_json(400, {"error": error})
                return

            if item["expiration_date"] is None:
                item["expiration_date"] = estimate_expiration_date(item["name"], item["category"])

            item_id = add_item(item["name"], item["quantity"], item["unit"],
                               item["expiration_date"], item["category"], user_id=user_id)
            log_activity(user_id, "added", item["name"])
            self._send_json(201, {"id": item_id, "name": item["name"]})

        elif parsed.path == "/api/estimate-expiration":
            data = self._read_json_body()
            name = data.get("name")
            category = data.get("category")
            estimated = estimate_expiration_date(name, category)
            self._send_json(200, {"expiration_date": estimated.isoformat()})

        elif parsed.path == "/api/shopping-list/add":
            data = self._read_json_body()
            item_name = data.get("item_name")
            user_id = data.get("user_id")
            if not item_name or not user_id:
                self._send_json(400, {"error": "item_name and user_id are required"})
                return
            added = add_to_shopping_list(user_id, item_name)
            self._send_json(200, {"added": added})

        elif parsed.path == "/api/scan":
            data = self._read_json_body()
            barcode = data.get("barcode")
            user_id = data.get("user_id")

            result = lookup_barcode_online(barcode)

            if user_id:
                if result:
                    log_activity(user_id, "scan_success", result["name"])
                else:
                    log_activity(user_id, "scan_failed", barcode)

            self._send_json(200, {
                "success": result is not None,
                "item_name": result["name"] if result else None,
                "category": result["category"] if result else None,
                "barcode": barcode,
            })

        elif parsed.path == "/api/shopping-list/suggestions":
            data = self._read_json_body()
            user_id = data.get("user_id")
            if not user_id:
                self._send_json(400, {"error": "user_id is required"})
                return
            wasted_items = get_frequently_wasted_items(user_id)
            added = []
            for name in wasted_items:
                if add_to_shopping_list(user_id, name, is_waste_suggestion=True):
                    added.append(name)
            self._send_json(200, {"added": added})

        elif parsed.path == "/api/shopping-list/remove":
            data = self._read_json_body()
            item_name = data.get("item_name")
            user_id = data.get("user_id")
            if item_name and user_id:
                remove_from_shopping_list(user_id, item_name)
            self._send_json(200, {"success": True})

        elif parsed.path == "/api/forgot-password":
            data = self._read_json_body()
            email = data.get("email")
            new_password = data.get("new_password")

            if not email or not new_password:
                self._send_json(400, {"error": "Email and new password are required"})
                return
            if len(new_password) < 6:
                self._send_json(400, {"error": "Password must be at least 6 characters"})
                return

            reset_password(email, new_password)
            # Always respond the same way, whether or not the email matched an
            # account, so a wrong-email attempt can't be used to find out which
            # emails are registered.
            self._send_json(200, {"success": True})

        elif parsed.path.startswith("/api/items/") and parsed.path.endswith("/status"):
            parts = parsed.path.split("/")
            try:
                item_id = int(parts[3])
            except (IndexError, ValueError):
                self._send_json(400, {"error": "Invalid item id"})
                return
            data = self._read_json_body()
            user_id = data.get("user_id")
            new_status = data.get("status")
            amount = data.get("amount")

            item = get_item(item_id)
            if item is None or item.user_id != user_id:
                self._send_json(404, {"error": "Item not found"})
                return
            if new_status not in ("used", "thrown_out"):
                self._send_json(400, {"error": "Invalid status"})
                return

            if amount is not None and amount < item.quantity:
                reduce_quantity(item_id, amount)
                add_item(item.name, amount, item.unit, item.expiration_date, item.category, status=new_status, user_id=user_id)
                unit_part = f" {item.unit}" if item.unit else ""
                log_activity(user_id, new_status, f"{amount}{unit_part} of {item.name}")
            else:
                if new_status in "used":
                    mark_item_used(item_id)
                else:
                    mark_item_discarded(item_id)
                log_activity(user_id, new_status, item.name)

            if new_status in ("used", "thrown_out"):
                add_to_shopping_list(user_id, item.name)

            self._send_json(200, {"success": True})

        elif parsed.path.startswith("/api/items/") and parsed.path.endswith("/edit"):
            parts = parsed.path.split("/")
            try:
                item_id = int(parts[3])
            except (IndexError, ValueError):
                self._send_json(400, {"error": "Invalid item id"})
                return
            data = self._read_json_body()
            user_id = data.get("user_id")

            item = get_item(item_id)
            if item is None or item.user_id != user_id:
                self._send_json(404, {"error": "Item not found"})
                return

            fields = {}
            if "name" in data:
                fields["name"] = data["name"]
            if "category" in data:
                fields["category"] = data["category"]
            if "expiration_date" in data:
                fields["expiration_date"] = data["expiration_date"]

            if fields:
                update_item(item_id, **fields)

            self._send_json(200, {"success": True})

        elif parsed.path == "/api/signup":
            data = self._read_json_body()
            name = data.get("name")
            email = data.get("email")
            password = data.get("password")
            household = data.get("household", 1)
            diet = data.get("diet", "None")

            if not name or not email or not password:
                self._send_json(400, {"error": "Missing required fields"})
                return

            user_id = create_user(name, email, password, household, diet)
            if user_id is None:
                self._send_json(409, {"error": "An account with that email already exists"})
                return

            self._send_json(201, get_user_by_email(email))

        elif parsed.path == "/api/login":
            data = self._read_json_body()
            email = data.get("email")
            password = data.get("password")

            if not verify_password(email, password):
                self._send_json(401, {"error": "Incorrect email or password"})
                return

            self._send_json(200, get_user_by_email(email))

        elif parsed.path.startswith("/api/users/") and parsed.path.endswith("/update"):
            parts = parsed.path.split("/")
            try:
                user_id = int(parts[3])
            except (IndexError, ValueError):
                self._send_json(400, {"error": "Invalid user id"})
                return
            data = self._read_json_body()
            update_user(user_id, household=data.get("household"), diet=data.get("diet"))
            self._send_json(200, {"success": True})

        else:
            self.send_error(404)


if __name__ == "__main__":
    init_db()
    init_users_db()
    init_activity_db()
    init_shopping_db()
    HTTPServer(("localhost", PORT), PantryRequestHandler).serve_forever()