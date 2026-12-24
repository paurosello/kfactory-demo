"""HTTP API on the standard library's http.server.

GET  /healthz         liveness and readiness
GET  /items           every item, sorted by sku; ?limit=N&offset=M reads one page,
                      with "next" set to the following page's path or null
GET  /items/<sku>     one item, with its notes rendered to HTML as notes_html
POST /items           create or replace an item; needs the X-Api-Key header
"""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from app.auth import write_allowed
from app.render import notes_html
from app.store import ValidationError

MAX_BODY = 64 * 1024
MAX_LIMIT = 100
MAX_OFFSET = 10 ** 18
DIGITS = re.compile(r"[0-9]+")


class QueryError(ValueError):
    """Raised when the query string of a request is not acceptable."""


def _single(params, name):
    values = params.get(name)
    if values is None:
        return None
    if len(values) != 1:
        raise QueryError("%s must be given at most once" % name)
    return values[0]


def _whole_number(text):
    """Returns the value of a string of ASCII digits, or None if it is not one.

    Leading zeros are ignored, and values of more than 18 significant digits come back as
    MAX_OFFSET, so int() never sees a string long enough to hit its digit limit.
    """
    if not DIGITS.fullmatch(text):
        return None
    significant = text.lstrip("0")
    if len(significant) > 18:
        return MAX_OFFSET
    return int(significant or "0")


def page_params(query):
    """Returns (limit, offset) from a GET /items query string; limit is None for no paging."""
    params = parse_qs(query, keep_blank_values=True)
    limit = _single(params, "limit")
    offset = _single(params, "offset")
    if limit is None:
        if offset is not None:
            raise QueryError("offset needs limit")
        return None, 0
    limit = _whole_number(limit)
    if limit is None or not 1 <= limit <= MAX_LIMIT:
        raise QueryError("limit must be a whole number from 1 to %d" % MAX_LIMIT)
    if offset is None:
        return limit, 0
    offset = _whole_number(offset)
    if offset is None:
        raise QueryError("offset must be a whole number, 0 or more")
    return limit, offset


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
            try:
                limit, offset = page_params(query)
            except QueryError as err:
                return self._error(400, str(err))
            items = inventory.list()
            if limit is None:
                return self._send(200, {"items": items})
            end = offset + limit
            following = "/items?limit=%d&offset=%d" % (limit, end) if end < len(items) else None
            return self._send(200, {"items": items[offset:end], "next": following})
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
