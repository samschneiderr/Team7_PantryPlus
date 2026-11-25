"""Server-side validation for new pantry items.

Mirrors the rules on the Add Item form so bad data is rejected even when a
request does not come from the form (a script, curl, another client).
"""
import math
from datetime import date

MAX_NAME_LENGTH = 60
MAX_QUANTITY = 9999


def validate_new_item(data, today=None):
    """Check the body of a POST /api/items request.

    Returns (item, None) with cleaned values when the data is valid, or
    (None, error_message) when it is not.
    """
    today = today or date.today()

    if not isinstance(data, dict):
        return None, "Request body must be a JSON object"

    # Name: required, trimmed, 60 characters max
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        return None, "Name is required"
    name = name.strip()
    if len(name) > MAX_NAME_LENGTH:
        return None, f"Name must be {MAX_NAME_LENGTH} characters or fewer"

    # Quantity: required, a number above 0, 9999 max
    raw_quantity = data.get("quantity")
    if raw_quantity is None or raw_quantity == "":
        return None, "Quantity is required"
    if isinstance(raw_quantity, bool):
        return None, "Quantity must be a number"
    try:
        quantity = float(raw_quantity)
    except (TypeError, ValueError):
        return None, "Quantity must be a number"
    if math.isnan(quantity) or math.isinf(quantity):
        return None, "Quantity must be a number"
    if quantity <= 0:
        return None, "Quantity must be above 0"
    if quantity > MAX_QUANTITY:
        return None, f"Quantity must be {MAX_QUANTITY} or less"

    # Unit and category: optional text
    cleaned = {}
    for field, label in (("unit", "Unit"), ("category", "Category")):
        value = data.get(field)
        if value is None:
            value = ""
        if not isinstance(value, str):
            return None, f"{label} must be text"
        cleaned[field] = value.strip()

    # Expiration date: optional, YYYY-MM-DD, cannot be in the past
    raw_date = data.get("expiration_date")
    expiration_date = None
    if raw_date not in (None, ""):
        if not isinstance(raw_date, str):
            return None, "Expiration date must be in YYYY-MM-DD format"
        try:
            expiration_date = date.fromisoformat(raw_date)
        except ValueError:
            return None, "Expiration date must be in YYYY-MM-DD format"
        if expiration_date < today:
            return None, "Expiration date can't be in the past"

    return {
        "name": name,
        "quantity": quantity,
        "unit": cleaned["unit"],
        "category": cleaned["category"],
        "expiration_date": expiration_date,
    }, None
    