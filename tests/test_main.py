import io
import os
import unittest
from contextlib import ExitStack, redirect_stdout
from unittest import mock

from app import __main__ as entry


def run_check(port=None, seed=None):
    """Runs python -m app --check in-process; returns (exit status, stdout, make_server mock)."""
    env = {k: v for k, v in os.environ.items() if k != "PORT"}
    if port is not None:
        env["PORT"] = port
    out = io.StringIO()
    with ExitStack() as stack:
        stack.enter_context(mock.patch.dict(os.environ, env, clear=True))
        make_server = stack.enter_context(mock.patch.object(entry, "make_server"))
        if seed is not None:
            stack.enter_context(mock.patch.object(entry, "SEED", seed))
        stack.enter_context(redirect_stdout(out))
        try:
            entry.main(["--check"])
            status = None
        except SystemExit as e:
            status = e.code
    return status, out.getvalue(), make_server


class CheckTest(unittest.TestCase):
    def test_valid_port_and_seed(self):
        for port in (None, "1", "8080", "65535"):
            with self.subTest(port=port):
                status, out, make_server = run_check(port)
                self.assertEqual(status, 0)
                self.assertIn("config ok", out)
                self.assertNotIn("listening on port", out)
                make_server.assert_not_called()

    def test_invalid_port(self):
        for port in ("0", "65536", "-1", "abc"):
            with self.subTest(port=port):
                status, out, make_server = run_check(port)
                self.assertEqual(status, 1)
                self.assertIn("PORT", out)
                self.assertIn(port, out)
                self.assertNotIn("config ok", out)
                make_server.assert_not_called()

    def test_invalid_seed_item(self):
        seed = ({"sku": "BOLT-M6", "name": "Hex bolt", "quantity": -1},)
        status, out, make_server = run_check("8080", seed)
        self.assertEqual(status, 1)
        self.assertIn("quantity must be a whole number, 0 or more", out)
        self.assertNotIn("config ok", out)
        make_server.assert_not_called()

    def test_without_check_starts_server(self):
        with mock.patch.dict(os.environ, {"PORT": "9123"}), mock.patch.object(entry, "make_server") as make_server, redirect_stdout(io.StringIO()) as out:
            entry.main([])
        make_server.assert_called_once()
        self.assertEqual(make_server.call_args[0][1], 9123)
        make_server.return_value.serve_forever.assert_called_once()
        self.assertIn("listening on port 9123", out.getvalue())


if __name__ == "__main__":
    unittest.main()
