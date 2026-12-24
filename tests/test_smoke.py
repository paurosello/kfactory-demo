"""Tests python -m app.smoke. Every service listens on 127.0.0.1 only."""

import io
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

import app.__main__ as app_main
from app import smoke

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# A stand-in service: answers GET /healthz with 200 and GET /items with ITEMS_STATUS, on PORT.
FAKE_SERVICE = textwrap.dedent("""
    import os, sys
    from http.server import BaseHTTPRequestHandler, HTTPServer

    if os.environ.get("PID_FILE"):
        with open(os.environ["PID_FILE"], "w") as f:
            f.write(str(os.getpid()))

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            status = 200 if self.path == "/healthz" else int(os.environ["ITEMS_STATUS"])
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()
        def log_message(self, *args):
            pass

    HTTPServer(("127.0.0.1", int(os.environ["PORT"])), H).serve_forever()
""")


class SmokeTest(unittest.TestCase):
    def run_smoke(self, command=None, startup_timeout=15.0):
        out = io.StringIO()
        code = smoke.run(command, startup_timeout=startup_timeout, out=out)
        return code, out.getvalue()

    def fake(self, items_status, pid_file=None):
        os.environ["ITEMS_STATUS"] = str(items_status)
        self.addCleanup(os.environ.pop, "ITEMS_STATUS", None)
        if pid_file:
            os.environ["PID_FILE"] = pid_file
            self.addCleanup(os.environ.pop, "PID_FILE", None)
        return [sys.executable, "-c", FAKE_SERVICE]

    def assert_not_running(self, pid_file):
        with open(pid_file) as f:
            pid = int(f.read())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_real_service_passes(self):
        code, output = self.run_smoke()
        self.assertEqual(code, 0, output)
        self.assertIn("smoke test ok", output)

    def test_command_line_exit_code_and_output(self):
        result = subprocess.run([sys.executable, "-m", "app.smoke"], cwd=ROOT, capture_output=True,
                                text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("smoke test ok", result.stdout)

    def test_both_200_passes_and_stops_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = os.path.join(tmp, "pid")
            code, output = self.run_smoke(self.fake(200, pid_file))
            self.assertEqual(code, 0, output)
            self.assertIn("smoke test ok", output)
            self.assert_not_running(pid_file)

    def test_non_200_fails_and_stops_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = os.path.join(tmp, "pid")
            code, output = self.run_smoke(self.fake(500, pid_file))
            self.assertEqual(code, 1)
            self.assertIn("GET /items answered 500, expected 200", output)
            self.assertNotIn("smoke test ok", output)
            self.assert_not_running(pid_file)

    def test_service_exiting_at_startup_fails(self):
        command = [sys.executable, "-c", "import no_such_module_for_smoke"]
        code, output = self.run_smoke(command)
        self.assertEqual(code, 1)
        self.assertIn("startup: the service exited with code 1", output)
        self.assertIn("no_such_module_for_smoke", output)

    def test_service_never_answering_fails_within_timeout(self):
        command = [sys.executable, "-c", "import time; time.sleep(60)"]
        code, output = self.run_smoke(command, startup_timeout=1.0)
        self.assertEqual(code, 1)
        self.assertIn("startup: the service did not answer", output)

    def test_call_failing_is_reported(self):
        port = smoke.free_port()
        with self.assertRaises(smoke.SmokeFailure) as ctx:
            smoke.check(port)
        self.assertIn("GET /healthz failed", str(ctx.exception))

    def test_real_service_listens_on_loopback_only(self):
        if not os.path.exists("/proc/net/tcp"):
            self.skipTest("needs /proc/net/tcp to read the listening address")
        listeners = []
        real_check = smoke.check

        def check_and_record(port):
            listeners.extend(tcp_listeners(port))
            real_check(port)

        with mock.patch.object(smoke, "check", check_and_record):
            code, output = self.run_smoke()
        self.assertEqual(code, 0, output)
        self.assertEqual(listeners, ["0100007F"])


def tcp_listeners(port):
    """Local IPv4 addresses (hex, as in /proc/net/tcp) listening on port."""
    found = []
    with open("/proc/net/tcp") as f:
        next(f)
        for line in f:
            fields = line.split()
            address, local_port = fields[1].split(":")
            if int(local_port, 16) == port and fields[3] == "0A":
                found.append(address)
    return found


class EntryPointTest(unittest.TestCase):
    """python -m app keeps listening on every interface; only smoke runs use loopback."""

    def bound_host(self, env):
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(app_main, "make_server") as make_server, \
                mock.patch("builtins.print"):
            app_main.main()
        return make_server.call_args[0][0]

    def test_default_is_every_interface(self):
        self.assertEqual(self.bound_host({"PORT": "1"}), "0.0.0.0")

    def test_bind_address_variable_is_ignored(self):
        self.assertEqual(self.bound_host({"PORT": "1", "BIND_ADDRESS": "127.0.0.1"}), "0.0.0.0")

    def test_smoke_run_does_not_change_service_environment(self):
        with mock.patch.object(smoke.subprocess, "Popen", side_effect=OSError("stop")) as popen:
            code = smoke.run(out=io.StringIO())
        self.assertEqual(code, 1)
        env = popen.call_args.kwargs["env"]
        self.assertEqual(set(env) - set(os.environ), {"PORT"})


if __name__ == "__main__":
    unittest.main()
