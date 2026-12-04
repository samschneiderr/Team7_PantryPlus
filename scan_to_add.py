"""
scan_to_add.py

Simulates the Scan-to-Add barcode function for PantryPlus (REQ002), and
also provides a real barcode lookup using the free Open Food Facts API.

Requirement being satisfied:
    "Scan and recognize barcodes on items added to pantry with >=98%
    success rate (REQ002). Log timestamp, item name, and barcode on entry."

Acceptance criteria:
    Calling the function with a barcode adds an item to the database.
"""

import random
import re
import sqlite3
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

# A tiny "known barcode" lookup table standing in for a real product API
# (e.g. UPC database). In the real app this would call an external service.
BARCODE_CATALOG = {
    "0123456789012": "Peanut Butter",
    "0234567890123": "Whole Wheat Bread",
    "0345678901234": "Canned Black Beans",
    "0456789012345": "Milk (1 Gallon)",
    "0567890123456": "Frozen Pizza",
}

SUCCESS_RATE = 0.98  # REQ002 requirement

# The clean, fixed set of categories the whole app uses (filter dropdown,
# Add Item form, and expiration estimates all agree on this list).
CLEAN_CATEGORIES = [
    "Produce", "Dairy", "Meat & Seafood", "Frozen", "Bakery",
    "Beverages", "Snacks", "Condiments", "Pantry", "Other",
]

# Keywords checked against Open Food Facts' raw category text plus the
# product name. Matching is whole-word only (see normalize_category), so
# "lemon" won't match inside "lemonade", "pepper" won't match inside
# "peppermint", etc. A product can match keywords from more than one
# category (e.g. "Chicken Meatballs with Cheese" matches both Meat &
# Seafood and Dairy) — normalize_category picks whichever category has
# the most matching keywords, not just the first one found.
CATEGORY_KEYWORDS = [
    ("Dairy", [
        "dairy", "dairies", "milk", "cheese", "cheeses",
        "yogurt", "yogurts", "yoghurt", "yoghurts", "cream", "butter",
    ]),
    ("Meat & Seafood", [
        "meat", "meats", "poultry", "fish", "seafood",
        "beef", "pork", "chicken", "turkey", "sausage", "sausages", "bacon",
        "meatball", "meatballs",
    ]),
    ("Frozen", ["frozen"]),
    ("Bakery", [
        "bread", "breads", "bakery", "pastry", "pastries",
        "cake", "cakes", "viennoiserie", "bagel", "bagels", "tortilla", "tortillas",
    ]),
    ("Beverages", [
        "beverage", "beverages", "drink", "drinks", "water",
        "juice", "juices", "soda", "sodas", "coffee", "tea",
        "lemonade", "lemonades",
    ]),
    ("Snacks", [
        "snack", "snacks", "chip", "chips", "candy", "candies",
        "chocolate", "chocolates", "biscuit", "biscuits", "cookie", "cookies",
    ]),
    ("Condiments", [
        "sauce", "sauces", "condiment", "condiments", "spread", "spreads",
        "dressing", "dressings", "ketchup", "mustard", "mayonnaise",
        "jam", "jams", "honey",
    ]),
    ("Pantry", [
        "canned", "cereal", "cereals", "pasta", "rice", "flour", "sugar",
        "grain", "grains", "legume", "legumes", "bean", "beans",
        "noodle", "noodles", "soup", "soups",
    ]),
    ("Produce", [
        "fruit", "fruits", "vegetable", "vegetables", "produce", "salad", "salads",
        "orange", "oranges", "banana", "bananas", "apple", "apples",
        "grape", "grapes", "grapefruit", "grapefruits",
        "strawberry", "strawberries", "blueberry", "blueberries",
        "raspberry", "raspberries", "blackberry", "blackberries",
        "melon", "melons", "watermelon", "watermelons", "cantaloupe", "cantaloupes",
        "pineapple", "pineapples", "mango", "mangoes", "mangos",
        "peach", "peaches", "pear", "pears", "plum", "plums",
        "cherry", "cherries", "kiwi", "kiwis",
        "lemon", "lemons", "lime", "limes", "avocado", "avocados",
        "tomato", "tomatoes", "potato", "potatoes", "onion", "onions", "garlic",
        "carrot", "carrots", "celery", "cucumber", "cucumbers",
        "lettuce", "spinach", "kale", "cabbage", "broccoli", "cauliflower",
        "pepper", "peppers", "squash", "zucchini", "zucchinis",
        "mushroom", "mushrooms", "corn", "asparagus",
        "beet", "beets", "radish", "radishes", "eggplant", "eggplants",
        "artichoke", "artichokes",
    ]),
]


def normalize_category(raw_categories_text, product_name=""):
    """Map Open Food Facts' raw category text (and the product name, as a
    backup signal) onto one of the clean categories in CLEAN_CATEGORIES.
    If a product matches keywords from more than one category (e.g. a
    chicken dish that also mentions cheese), whichever category has the
    most matching keywords wins. Returns "Other" if nothing matches."""
    text = f"{raw_categories_text or ''} {product_name or ''}".lower()

    best_category = None
    best_score = 0
    for clean_category, keywords in CATEGORY_KEYWORDS:
        score = sum(1 for keyword in keywords if re.search(rf"\b{re.escape(keyword)}\b", text))
        if score > best_score:
            best_score = score
            best_category = clean_category

    return best_category or "Other"


def _init_db(db_path="pantry.db"):
    """Create the pantry_items and scan_log tables if they don't exist."""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pantry_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            barcode TEXT NOT NULL,
            added_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS scan_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            barcode TEXT NOT NULL,
            item_name TEXT,
            timestamp TEXT NOT NULL,
            success INTEGER NOT NULL
        )
    """)
    conn.commit()
    return conn


def simulate_scan_success(success_rate=SUCCESS_RATE):
    """
    Simulates sensor/camera scan reliability.
    Returns True ~98% of the time, False otherwise, per REQ002.
    """
    return random.random() < success_rate


def scan_to_add(barcode, db_path="pantry.db", conn=None):
    """
    Simulates scanning a barcode and adding the recognized item to the
    pantry database.

    Args:
        barcode (str): the barcode string being scanned.
        db_path (str): path to the sqlite database file.
        conn: optional existing sqlite3 connection (mainly for tests).

    Returns:
        dict: {
            "success": bool,
            "item_name": str or None,
            "barcode": str,
            "timestamp": ISO 8601 string,
        }
    """
    own_conn = False
    if conn is None:
        conn = _init_db(db_path)
        own_conn = True

    timestamp = datetime.now(timezone.utc).isoformat()
    cur = conn.cursor()

    # Step 1: simulate scan hardware reliability (REQ002: >=98% success)
    scan_ok = simulate_scan_success()

    # Step 2: even a "successful" scan can hit an unrecognized barcode
    item_name = BARCODE_CATALOG.get(barcode) if scan_ok else None
    success = scan_ok and item_name is not None

    # Step 3: log every attempt (timestamp, item name, barcode) per REQ002
    cur.execute(
        "INSERT INTO scan_log (barcode, item_name, timestamp, success) "
        "VALUES (?, ?, ?, ?)",
        (barcode, item_name, timestamp, int(success)),
    )

    # Step 4: on success, add the item to the pantry database
    if success:
        cur.execute(
            "INSERT INTO pantry_items (item_name, barcode, added_at) "
            "VALUES (?, ?, ?)",
            (item_name, barcode, timestamp),
        )

    conn.commit()
    if own_conn:
        conn.close()

    return {
        "success": success,
        "item_name": item_name,
        "barcode": barcode,
        "timestamp": timestamp,
    }


def lookup_barcode_online(barcode, timeout=5):
    """
    Look up a real product by barcode using the free, public Open Food
    Facts API (no API key required). Returns {"name": str, "category": str}
    if the product is found, or None if it's not found or the request fails.
    The category is normalized to one of CLEAN_CATEGORIES.
    """
    url = f"https://world.openfoodfacts.org/api/v2/product/{barcode}.json?fields=product_name,categories"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            data = json.loads(response.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None

    if data.get("status") != 1:
        return None

    product = data.get("product", {})
    name = product.get("product_name")
    if not name:
        return None

    raw_categories = product.get("categories", "")
    category = normalize_category(raw_categories, name)

    return {"name": name, "category": category}


if __name__ == "__main__":
    # Quick manual demo
    test_barcode = "0123456789012"
    result = scan_to_add(test_barcode)
    print(result)