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

    def add_items(self):
        self.post({"sku": "WASHER-M6", "name": "Washer", "quantity": 1})
        self.post({"sku": "NUT-M6", "name": "Hex nut", "quantity": 3})
        self.post({"sku": "ANCHOR-8", "name": "Anchor", "quantity": 10})

    def test_list_sort_by_quantity(self):
        self.add_items()
        status, body = self.request("GET", "/items?sort=quantity")
        self.assertEqual(status, 200)
        self.assertEqual([(i["sku"], i["quantity"]) for i in body["items"]],
                         [("WASHER-M6", 1), ("BOLT-M6", 3), ("NUT-M6", 3), ("ANCHOR-8", 10)])

    def test_list_sort_by_quantity_ties_in_sku_order(self):
        self.post({"sku": "AXLE-1", "name": "Axle", "quantity": 3})
        self.post({"sku": "ZIP-1", "name": "Zip tie", "quantity": 3})
        status, body = self.request("GET", "/items?sort=quantity")
        self.assertEqual(status, 200)
        self.assertEqual([i["sku"] for i in body["items"]], ["AXLE-1", "BOLT-M6", "ZIP-1"])

    def test_list_sort_invalid_value(self):
        for query in ("sort=name", "sort=", "sort", "sort=QUANTITY", "sort=quantity&sort=name"):
            status, body = self.request("GET", "/items?" + query)
            self.assertEqual(status, 400, query)
            self.assertIn("error", body)

    def test_list_without_sort_in_sku_order(self):
        self.add_items()
        expected = self.server.inventory.list()
        status, body = self.request("GET", "/items")
        self.assertEqual(status, 200)
        self.assertEqual([i["sku"] for i in body["items"]], ["ANCHOR-8", "BOLT-M6", "NUT-M6", "WASHER-M6"])
        self.assertEqual(body, {"items": expected})
        self.assertEqual(self.request("GET", "/items?other=1"), (200, {"items": expected}))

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
