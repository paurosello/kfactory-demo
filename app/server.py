"""HTTP API on the standard library's http.server.

GET  /healthz         liveness and readiness
GET  /items?below=n   items with quantity < n, sorted by sku
GET  /items           every item, sorted by sku
GET  /items/<sku>     one item, with its notes rendered to HTML as notes_html
POST /items           create or replace an item; needs the X-Api-Key header
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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

    def _parse_below(self):
        """Return (value, bad) where value is the int or None, and bad is
        True when the query string contains an invalid below parameter."""
        query = self.path.split("?", 1)[1] if "?" in self.path else ""
        for param in query.split("&"):
            parts = param.split("=", 1)
            if parts[0] == "below":
                if len(parts) < 2:
                    return (None, True)
                raw = parts[1]
                try:
                    value = int(raw)
                except ValueError:
                    return (None, True)
                if value < 0:
                    return (None, True)
                return (value, False)
        return (None, False)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        inventory = self.server.inventory
        if path == "/healthz":
            return self._send(200, {"status": "ok"})
        if path == "/items":
            below, bad = self._parse_below()
            if bad:
                return self._error(400, "below must be a whole number, 0 or more")
            items = inventory.list()
            if below is not None:
                items = [i for i in items if i["quantity"] < below]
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
