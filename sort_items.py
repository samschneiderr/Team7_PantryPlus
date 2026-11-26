from db.pantry_db import get_all_items, get_items_for_user

SORT_OPTIONS = ("expiration", "name", "quantity")


def sort_items(items, sort_by="expiration", descending=False):
    """
    Return items sorted by expiration date, name, or quantity.

    Items with no expiration date always go last when sorting by expiration.
    Name sorting ignores case.
    """
    if sort_by not in SORT_OPTIONS:
        raise ValueError(f"Invalid sort option {sort_by!r}. Expected one of {SORT_OPTIONS}.")

    if sort_by == "expiration":
        dated = [item for item in items if item.expiration_date is not None]
        undated = [item for item in items if item.expiration_date is None]
        dated.sort(key=lambda item: item.expiration_date, reverse=descending)
        return dated + undated

    if sort_by == "name":
        return sorted(items, key=lambda item: item.name.lower(), reverse=descending)

    return sorted(items, key=lambda item: item.quantity, reverse=descending)


def get_items_sorted_by_expiration(user_id=None):
    """Return pantry items sorted by expiration date, soonest first."""
    items = get_items_for_user(user_id) if user_id is not None else get_all_items()
    return sort_items(items, "expiration")
