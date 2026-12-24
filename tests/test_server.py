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

    def test_low_stock_in_get_responses(self):
        for sku, quantity, low in [("Q49", 49, True), ("Q50", 50, False), ("Q0", 0, True)]:
            self.server.inventory.put({"sku": sku, "name": "n", "quantity": quantity})
            with self.subTest(sku=sku):
                status, body = self.request("GET", "/items/" + sku)
                self.assertEqual(status, 200)
                self.assertIs(body["low_stock"], low)
                self.assertIn("notes_html", body)
        status, body = self.request("GET", "/items")
        self.assertEqual(status, 200)
        flags = {i["sku"]: i["low_stock"] for i in body["items"]}
        self.assertEqual(flags, {"BOLT-M6": True, "Q0": True, "Q49": True, "Q50": False})
        for item in body["items"]:
            self.assertEqual(set(item), {"sku", "name", "quantity", "notes", "low_stock"})

    def test_post_rejects_low_stock_and_omits_it(self):
        status, body = self.post({"sku": "A1", "name": "a", "quantity": 1, "low_stock": False})
        self.assertEqual((status, body), (400, {"error": "unknown fields: low_stock"}))
        self.assertIsNone(self.server.inventory.get("A1"))
        status, body = self.post({"sku": "A1", "name": "a", "quantity": 1})
        self.assertEqual(status, 201)
        self.assertEqual(body, {"sku": "A1", "name": "a", "quantity": 1, "notes": ""})
        status, body = self.post({"sku": "A1", "name": "a", "quantity": 60})
        self.assertEqual(status, 200)
        self.assertNotIn("low_stock", body)
        self.assertNotIn("low_stock", self.server.inventory.get("A1"))


if __name__ == "__main__":
    unittest.main()
