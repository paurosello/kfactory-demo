"""Runs the real server on 127.0.0.1 with an ephemeral port; no other network."""

import http.client
import json
import threading
import unittest

from app.server import MAX_BODY, make_server
from app.store import Inventory

KEY = "test-key"


class ServerTest(unittest.TestCase):
    def setUp(self):
        inventory = Inventory([{"sku": "BOLT-M6", "name": "Hex bolt", "quantity": 3, "notes": "**zinc**"}])
        self.server = make_server("127.0.0.1", 0, inventory, KEY)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            return resp.status, json.loads(resp.read())
        finally:
            conn.close()

    def post(self, payload, key=KEY):
        headers = {"Content-Type": "application/json"}
        if key is not None:
            headers["X-Api-Key"] = key
        return self.request("POST", "/items", json.dumps(payload), headers)

    def test_healthz(self):
        self.assertEqual(self.request("GET", "/healthz"), (200, {"status": "ok"}))

    def test_list(self):
        status, body = self.request("GET", "/items")
        self.assertEqual(status, 200)
        self.assertEqual([i["sku"] for i in body["items"]], ["BOLT-M6"])

    def test_list_empty(self):
        inventory = Inventory([])
        server = make_server("127.0.0.1", 0, inventory, KEY)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
            conn.request("GET", "/items")
            resp = conn.getresponse()
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read())
            self.assertEqual(body["items"], [])
            self.assertEqual(body["count"], 0)
        finally:
            conn.close()
            server.shutdown()
            server.server_close()
            thread.join()

    def test_list_with_two_items(self):
        inventory = Inventory([
            {"sku": "BOLT-M6", "name": "Hex bolt", "quantity": 3, "notes": ""},
            {"sku": "WASHER-M6", "name": "Washer", "quantity": 10, "notes": ""},
        ])
        server = make_server("127.0.0.1", 0, inventory, KEY)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
            conn.request("GET", "/items")
            resp = conn.getresponse()
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read())
            self.assertEqual(body["count"], 2)
            self.assertEqual([i["sku"] for i in body["items"]], ["BOLT-M6", "WASHER-M6"])
        finally:
            conn.close()
            server.shutdown()
            server.server_close()
            thread.join()

    def test_get_renders_notes(self):
        status, body = self.request("GET", "/items/BOLT-M6")
        self.assertEqual(status, 200)
        self.assertEqual(body["notes_html"], "<p><strong>zinc</strong></p>")

    def test_get_missing_and_unknown_path(self):
        self.assertEqual(self.request("GET", "/items/NOPE")[0], 404)
        self.assertEqual(self.request("GET", "/other")[0], 404)

    def test_post_create_then_update(self):
        status, body = self.post({"sku": "NUT-M6", "name": "Hex nut", "quantity": 5})
        self.assertEqual(status, 201)
        self.assertEqual(body["notes"], "")
        status, body = self.post({"sku": "NUT-M6", "name": "Hex nut", "quantity": 6})
        self.assertEqual((status, body["quantity"]), (200, 6))
        self.assertEqual(self.request("GET", "/items/NUT-M6")[1]["quantity"], 6)

    def test_post_needs_key(self):
        self.assertEqual(self.post({"sku": "A1", "name": "a", "quantity": 1}, key=None)[0], 403)
        self.assertEqual(self.post({"sku": "A1", "name": "a", "quantity": 1}, key="wrong")[0], 403)
        self.assertIsNone(self.server.inventory.get("A1"))

    def test_post_rejects_bad_input(self):
        self.assertEqual(self.post({"sku": "A1", "name": "a", "quantity": -1})[0], 400)
        headers = {"X-Api-Key": KEY}
        self.assertEqual(self.request("POST", "/items", "{not json", headers)[0], 400)
        self.assertEqual(self.request("POST", "/items", "x" * (MAX_BODY + 1), headers)[0], 413)
        self.assertEqual(self.request("POST", "/other", "{}", headers)[0], 404)


if __name__ == "__main__":
    unittest.main()
