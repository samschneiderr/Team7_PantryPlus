"""
Estimates a reasonable expiration date for a pantry item based on its name
and/or category, since most items don't come with an expiration date from
a barcode lookup. This is a starting point the user can always edit.

Checks happen in this order, most specific first:
  1. A specific food name match (milk, chicken, banana, etc.)
  2. A category-level default (Produce, Dairy, Meat & Seafood, etc.)
  3. A generic fallback if nothing else matched
"""
import re
from datetime import date, timedelta

# Checked first, in order. Each entry is a list of whole-word keywords to
# look for in the item's name, and how many days it typically lasts once
# it's in the fridge/pantry. Whole-word matching avoids false hits like
# "lemon" matching inside "lemonade".
NAME_SHELF_LIFE_RULES = [
    (["milk"], 7),
    (["yogurt", "yogurts", "yoghurt", "yoghurts"], 14),
    (["cheese", "cheeses"], 21),
    (["cream"], 10),
    (["butter"], 60),
    (["egg", "eggs"], 21),
    (["ground beef", "ground turkey", "ground pork", "ground chicken"], 2),
    (["bacon"], 7),
    (["sausage", "sausages"], 7),
    (["fish", "salmon", "shrimp", "seafood"], 2),
    (["chicken", "turkey", "pork", "beef", "steak"], 3),
    (["lettuce", "spinach", "kale"], 5),
    (["strawberry", "strawberries", "blueberry", "blueberries",
      "raspberry", "raspberries", "blackberry", "blackberries"], 5),
    (["banana", "bananas"], 5),
    (["avocado", "avocados"], 5),
    (["mushroom", "mushrooms"], 7),
    (["tomato", "tomatoes"], 7),
    (["cucumber", "cucumbers", "zucchini", "zucchinis", "squash"], 7),
    (["broccoli", "cauliflower", "cabbage"], 7),
    (["melon", "melons", "watermelon", "watermelons", "cantaloupe", "cantaloupes",
      "pineapple", "pineapples", "mango", "mangoes", "mangos",
      "peach", "peaches", "pear", "pears", "plum", "plums",
      "cherry", "cherries", "kiwi", "kiwis"], 7),
    (["apple", "apples"], 21),
    (["orange", "oranges", "lemon", "lemons", "lime", "limes",
      "grapefruit", "grapefruits"], 14),
    (["carrot", "carrots", "celery", "beet", "beets", "radish", "radishes"], 21),
    (["potato", "potatoes", "onion", "onions", "garlic"], 30),
    (["bread", "breads", "bagel", "bagels", "tortilla", "tortillas"], 5),
    (["cake", "cakes", "pastry", "pastries"], 4),
    (["lemonade", "lemonades"], 7),
    (["juice", "juices"], 10),
    (["soda", "sodas"], 180),
    (["water"], 365),
    (["coffee", "tea"], 180),
]

# Fallback when no specific food name matched, based on the item's clean
# category (from scan_to_add.normalize_category).
CATEGORY_SHELF_LIFE_DAYS = {
    "Produce": 7,
    "Dairy": 10,
    "Meat & Seafood": 3,
    "Frozen": 90,
    "Bakery": 5,
    "Beverages": 30,
    "Snacks": 60,
    "Condiments": 180,
    "Pantry": 270,
    "Other": 14,
}

DEFAULT_SHELF_LIFE_DAYS = 14  # used if category is missing/unrecognized too


def _matches_any(text, keywords):
    return any(re.search(rf"\b{re.escape(keyword)}\b", text) for keyword in keywords)


def estimate_expiration_date(name, category=None, today=None):
    """Return an estimated expiration date (a date object) based on the
    item's name first, then its category, then a generic fallback. Always
    returns a date, never None, so it can be used as a safe default when
    the user hasn't entered one."""
    today = today or date.today()
    text = (name or "").lower()

    for keywords, days in NAME_SHELF_LIFE_RULES:
        if _matches_any(text, keywords):
            return today + timedelta(days=days)

    days = CATEGORY_SHELF_LIFE_DAYS.get(category, DEFAULT_SHELF_LIFE_DAYS)
    return today + timedelta(days=days)