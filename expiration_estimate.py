"""
Estimates a reasonable expiration date for a pantry item based on its name
and/or category, since most items don't come with an expiration date from
a barcode lookup. This is a starting point the user can always edit.
"""
from datetime import date, timedelta

# Checked in order, first match wins. Each entry is a list of keywords to
# look for in the combined "name + category" text, and how many days from
# today that kind of food typically lasts once it's in the pantry/fridge.
SHELF_LIFE_RULES = [
    (["milk"], 7),
    (["yogurt"], 14),
    (["cheese"], 21),
    (["egg"], 21),
    (["bread", "bagel", "tortilla"], 5),
    (["meat", "beef", "pork", "chicken", "turkey", "fish", "seafood"], 3),
    (["frozen"], 90),
    (["canned", "can "], 365),
    (["fruit", "vegetable", "produce"], 7),
    (["dairy"], 10),
    (["pasta", "rice", "grain", "cereal", "flour", "sugar"], 180),
]

DEFAULT_SHELF_LIFE_DAYS = 14  # used when nothing above matches


def estimate_expiration_date(name, category=None, today=None):
    """Return an estimated expiration date (a date object) based on the
    item's name and category. Always returns a date, never None, so it can
    be used as a safe fallback when the user hasn't entered one."""
    today = today or date.today()
    text = f"{name or ''} {category or ''}".lower()

    for keywords, days in SHELF_LIFE_RULES:
        if any(keyword in text for keyword in keywords):
            return today + timedelta(days=days)

    return today + timedelta(days=DEFAULT_SHELF_LIFE_DAYS)