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


class PagingTest(unittest.TestCase):
    """GET /items?limit=&offset= on six items; reuses ServerTest's server setup, not its tests."""

    SKUS = ["A1", "B2", "C3", "D4", "E5"]
    tearDown = ServerTest.tearDown
    request = ServerTest.request

    def setUp(self):
        ServerTest.setUp(self)
        for sku in reversed(self.SKUS):
            self.server.inventory.put({"sku": sku, "name": sku, "quantity": 1})
        self.all_skus = sorted(self.SKUS + ["BOLT-M6"])  # 6 items

    def page(self, query):
        status, body = self.request("GET", "/items?" + query)
        self.assertEqual(status, 200, body)
        return [i["sku"] for i in body["items"]], body["next"]

    def assert_bad(self, query):
        status, body = self.request("GET", "/items?" + query)
        self.assertEqual(status, 400, query)
        self.assertIsInstance(body.get("error"), str, query)
        self.assertTrue(body["error"], query)

    def test_no_query_lists_everything_without_next(self):
        status, body = self.request("GET", "/items")
        self.assertEqual(status, 200)
        self.assertEqual(list(body), ["items"])
        self.assertEqual([i["sku"] for i in body["items"]], self.all_skus)

    def test_first_page(self):
        self.assertEqual(self.page("limit=2"), (self.all_skus[0:2], "/items?limit=2&offset=2"))

    def test_following_pages(self):
        self.assertEqual(self.page("limit=2&offset=2"), (self.all_skus[2:4], "/items?limit=2&offset=4"))
        self.assertEqual(self.page("offset=1&limit=2"), (self.all_skus[1:3], "/items?limit=2&offset=3"))

    def test_last_page_has_null_next(self):
        self.assertEqual(self.page("limit=2&offset=4"), (self.all_skus[4:6], None))  # exactly full
        self.assertEqual(self.page("limit=4&offset=4"), (self.all_skus[4:6], None))  # partly full
        self.assertEqual(self.page("limit=100"), (self.all_skus, None))  # larger than the list
        self.assertEqual(self.page("limit=6"), (self.all_skus, None))

    def test_offset_past_end(self):
        self.assertEqual(self.page("limit=2&offset=6"), ([], None))
        self.assertEqual(self.page("limit=2&offset=1000"), ([], None))
        self.assertEqual(self.page("limit=2&offset=" + "9" * 5000), ([], None))
        self.assertEqual(self.page("limit=2&offset=" + "0" * 5000 + "2"), (self.all_skus[2:4], "/items?limit=2&offset=4"))

    def test_limit_bounds_accepted(self):
        self.assertEqual(self.page("limit=1"), (self.all_skus[0:1], "/items?limit=1&offset=1"))
        self.assertEqual(self.page("limit=100&offset=0"), (self.all_skus, None))
        self.assertEqual(self.page("limit=2&offset=0"), (self.all_skus[0:2], "/items?limit=2&offset=2"))

    def test_bad_limit(self):
        for value in ["0", "101", "-1", "abc", "", "+2", "%2B2", "2.5", "%202", "2%20", "%D9%A2", "1e1", "0x2"]:
            self.assert_bad("limit=" + value)
        self.assert_bad("limit")
        self.assert_bad("limit=" + "9" * 5000)
        self.assert_bad("limit=" + "0" * 5000)

    def test_limit_with_leading_zeros(self):
        self.assertEqual(self.page("limit=" + "0" * 5000 + "2"), (self.all_skus[0:2], "/items?limit=2&offset=2"))
        self.assertEqual(self.page("limit=002&offset=02"), (self.all_skus[2:4], "/items?limit=2&offset=4"))

    def test_bad_offset(self):
        for value in ["-1", "abc", "", "+2", "%2B2", "2.5", "%202", "%D9%A2", "1e1"]:
            self.assert_bad("limit=2&offset=" + value)

    def test_offset_without_limit(self):
        self.assert_bad("offset=0")
        self.assert_bad("offset=2")

    def test_repeated_parameters(self):
        self.assert_bad("limit=2&limit=2")
        self.assert_bad("limit=2&offset=0&offset=2")

    def test_error_body(self):
        self.assertEqual(self.request("GET", "/items?limit=0"),
                         (400, {"error": "limit must be a whole number from 1 to 100"}))
        self.assertEqual(self.request("GET", "/items?limit=2&offset=-1"),
                         (400, {"error": "offset must be a whole number, 0 or more"}))
        self.assertEqual(self.request("GET", "/items?offset=2"), (400, {"error": "offset needs limit"}))
        self.assertEqual(self.request("GET", "/items?limit=" + "9" * 5000),
                         (400, {"error": "limit must be a whole number from 1 to 100"}))
        self.assertEqual(self.request("GET", "/items?limit=2&limit=3"),
                         (400, {"error": "limit must be given at most once"}))


if __name__ == "__main__":
    unittest.main()
