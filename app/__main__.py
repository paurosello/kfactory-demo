"""Runs the service: python -m app

python -m app --check   validates PORT and the seed items, prints "config ok" and exits 0,
                        or prints the problem and exits 1, without starting the server

PORT                port to listen on (default 8080)
INVENTORY_API_KEY   key that POST /items must present; unset means read-only
"""

import os
import sys

from app.server import make_server
from app.store import Inventory, ValidationError, validate

SEED = (
    {"sku": "BOLT-M6", "name": "Hex bolt M6x20", "quantity": 240, "notes": "Zinc plated. Sold in **boxes of 20**."},
    {"sku": "NUT-M6", "name": "Hex nut M6", "quantity": 500, "notes": ""},
)


def check():
    """Validates PORT and SEED without starting the server. Returns the exit status."""
    raw = os.environ.get("PORT", "8080")
    try:
        port = int(raw)
    except ValueError:
        print("PORT must be an integer from 1 to 65535, got %r" % raw)
        return 1
    if not 1 <= port <= 65535:
        print("PORT must be an integer from 1 to 65535, got %r" % raw)
        return 1
    for item in SEED:
        try:
            validate(item)
        except ValidationError as e:
            print("seed item %r is invalid: %s" % (item.get("sku") if isinstance(item, dict) else item, e))
            return 1
    print("config ok")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--check" in argv:
        sys.exit(check())
    port = int(os.environ.get("PORT", "8080"))
    server = make_server("0.0.0.0", port, Inventory(SEED), os.environ.get("INVENTORY_API_KEY"))  # nosec B104: a container listens on all interfaces
    print("listening on port %d" % port, flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
