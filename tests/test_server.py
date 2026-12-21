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

    def test_list_max_quantity_filters_with_boundary(self):
        for sku, quantity in (("A-300", 300), ("B-301", 301), ("C-0", 0)):
            self.assertEqual(self.post({"sku": sku, "name": sku, "quantity": quantity})[0], 201)
        status, body = self.request("GET", "/items?max_quantity=300")
        self.assertEqual(status, 200)
        self.assertEqual([i["sku"] for i in body["items"]], ["A-300", "BOLT-M6", "C-0"])
        self.assertEqual(set(body), {"items"})
        status, body = self.request("GET", "/items?max_quantity=0")
        self.assertEqual((status, [i["sku"] for i in body["items"]]), (200, ["C-0"]))
        status, body = self.request("GET", "/items?max_quantity=2")
        self.assertEqual((status, [i["sku"] for i in body["items"]]), (200, ["C-0"]))

    def test_list_without_max_quantity_returns_all(self):
        self.assertEqual(self.post({"sku": "A-301", "name": "a", "quantity": 301})[0], 201)
        status, body = self.request("GET", "/items")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"items": self.server.inventory.list()})
        self.assertEqual([i["sku"] for i in body["items"]], ["A-301", "BOLT-M6"])

    def test_list_max_quantity_accepts_large_and_zero_padded_values(self):
        self.assertEqual(self.post({"sku": "BIG", "name": "big", "quantity": 10 ** 20})[0], 201)
        for value, skus in (
            ("000000000000000000000003", ["BOLT-M6"]),
            ("100000000000000000000", ["BIG", "BOLT-M6"]),
            ("9" * 5000, ["BIG", "BOLT-M6"]),
            ("0" * 5000 + "3", ["BOLT-M6"]),
        ):
            status, body = self.request("GET", "/items?max_quantity=" + value)
            self.assertEqual((status, [i["sku"] for i in body["items"]]), (200, skus), value[:30])

    def test_list_rejects_bad_max_quantity(self):
        for value in ("abc", "-1", "", "1.5", "+3"):
            status, body = self.request("GET", "/items?max_quantity=" + value)
            self.assertEqual(status, 400, value)
            self.assertIn("error", body)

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
