"""In-memory inventory with input validation. Thread-safe; no I/O."""

import re
import threading

SKU_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9-]{0,31}$")
MAX_NAME = 100
MAX_NOTES = 2000


class ValidationError(ValueError):
    """Raised when an item submitted by a client is not acceptable."""


def validate(data):
    """Returns a clean item dict built from client data, or raises ValidationError."""
    if not isinstance(data, dict):
        raise ValidationError("body must be a JSON object")
    unknown = sorted(set(data) - {"sku", "name", "quantity", "notes"})
    if unknown:
        raise ValidationError("unknown fields: " + ", ".join(unknown))

    sku = data.get("sku")
    if not isinstance(sku, str) or not SKU_PATTERN.match(sku):
        raise ValidationError("sku must be 1 to 32 characters: A-Z, 0-9 and '-', not starting with '-'")

    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > MAX_NAME:
        raise ValidationError("name must be a non-empty string of at most %d characters" % MAX_NAME)

    quantity = data.get("quantity")
    if not isinstance(quantity, int) or quantity < 0:
        raise ValidationError("quantity must be a whole number, 0 or more")

    notes = data.get("notes", "")
    if not isinstance(notes, str) or len(notes) > MAX_NOTES:
        raise ValidationError("notes must be a string of at most %d characters" % MAX_NOTES)

    return {"sku": sku, "name": name.strip(), "quantity": quantity, "notes": notes}


class Inventory:
    def __init__(self, items=()):
        self._items = {}
        self._lock = threading.Lock()
        for item in items:
            self.put(item)

    def list(self):
        with self._lock:
            return [dict(self._items[sku]) for sku in sorted(self._items)]

    def get(self, sku):
        with self._lock:
            item = self._items.get(sku)
            return dict(item) if item is not None else None

    def summary(self):
        """Returns the number of items and the sum of their quantities."""
        with self._lock:
            return {
                "items": len(self._items),
                "total_quantity": sum(item["quantity"] for item in self._items.values()),
            }

    def put(self, data):
        """Validates and stores an item. Returns (item, created)."""
        item = validate(data)
        with self._lock:
            created = item["sku"] not in self._items
            self._items[item["sku"]] = item
            return dict(item), created
