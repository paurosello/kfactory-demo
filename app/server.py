"""HTTP API on the standard library's http.server.

GET  /healthz         liveness and readiness
GET  /items           every item, sorted by sku; ?max_quantity=N keeps only items
                      whose quantity is at most N (a non-negative integer)
GET  /items/<sku>     one item, with its notes rendered to HTML as notes_html
POST /items           create or replace an item; needs the X-Api-Key header
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from app.auth import write_allowed
from app.render import notes_html
from app.store import ValidationError

MAX_BODY = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    server_version = "inventory"
    sys_version = ""

    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status, message):
        self._send(status, {"error": message})

    def do_GET(self):
        path, _, query = self.path.partition("?")
        inventory = self.server.inventory
        if path == "/healthz":
            return self._send(200, {"status": "ok"})
        if path == "/items":
            items = inventory.list()
            values = parse_qs(query, keep_blank_values=True).get("max_quantity")
            if values is not None:
                value = values[0]
                if not value or not all(c in "0123456789" for c in value):
                    return self._error(400, "max_quantity must be a non-negative integer")
                try:
                    limit = int(value.lstrip("0") or "0")
                except ValueError:
                    # too many digits for int(): larger than any stored quantity
                    limit = None
                if limit is not None:
                    items = [item for item in items if item["quantity"] <= limit]
            return self._send(200, {"items": items})
        if path.startswith("/items/"):
            item = inventory.get(path[len("/items/"):])
            if item is None:
                return self._error(404, "no such item")
            item["notes_html"] = notes_html(item["notes"])
            return self._send(200, item)
        return self._error(404, "not found")

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/items":
            return self._error(404, "not found")
        if not write_allowed(self.headers.get("X-Api-Key"), self.server.api_key):
            return self._error(403, "writes need a valid X-Api-Key header")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self._error(411, "Content-Length required")
        if length < 0 or length > MAX_BODY:
            return self._error(413, "body larger than %d bytes" % MAX_BODY)
        try:
            data = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeDecodeError):
            return self._error(400, "body is not valid JSON")
        try:
            item, created = self.server.inventory.put(data)
        except ValidationError as err:
            return self._error(400, str(err))
        return self._send(201 if created else 200, item)


def make_server(host, port, inventory, api_key):
    server = ThreadingHTTPServer((host, port), Handler)
    server.inventory = inventory
    server.api_key = api_key
    return server
