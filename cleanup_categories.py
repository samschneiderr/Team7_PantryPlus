"""
One-time cleanup: re-normalizes every existing pantry item's category
using the same normalize_category() function now used for new items.
Run this once after updating scan_to_add.py, then you can delete this file.
"""
import sqlite3
from scan_to_add import normalize_category

DB_PATH = "pantry.db"


def main():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT id, name, category FROM pantry_items").fetchall()

    updated = 0
    for item_id, name, category in rows:
        clean_category = normalize_category(category, name)
        if clean_category != category:
            conn.execute(
                "UPDATE pantry_items SET category = ? WHERE id = ?",
                (clean_category, item_id),
            )
            updated += 1

    conn.commit()
    conn.close()
    print(f"Updated {updated} of {len(rows)} items.")


if __name__ == "__main__":
    main()