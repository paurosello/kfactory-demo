"""Runs the service: python -m app

PORT                port to listen on (default 8080)
BIND_ADDRESS        address to listen on (default 0.0.0.0, every interface)
INVENTORY_API_KEY   key that POST /items must present; unset means read-only
"""

import os

from app.server import make_server
from app.store import Inventory

SEED = (
    {"sku": "BOLT-M6", "name": "Hex bolt M6x20", "quantity": 240, "notes": "Zinc plated. Sold in **boxes of 20**."},
    {"sku": "NUT-M6", "name": "Hex nut M6", "quantity": 500, "notes": ""},
)


def main():
    port = int(os.environ.get("PORT", "8080"))
    host = os.environ.get("BIND_ADDRESS") or "0.0.0.0"  # nosec B104: a container listens on all interfaces
    server = make_server(host, port, Inventory(SEED), os.environ.get("INVENTORY_API_KEY"))
    print("listening on port %d" % port, flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
