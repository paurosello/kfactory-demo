"""Smoke test: python -m app.smoke

Starts the service through its normal entry point (what python -m app runs) on a free port,
listening on 127.0.0.1 only, calls GET /healthz and GET /items, and stops the service again. Prints "smoke test ok" and exits 0
when both calls answer 200; otherwise prints what went wrong and exits 1.
"""

import http.client
import os
import socket
import subprocess  # nosec B404: runs the service itself, with a fixed argument list
import sys
import tempfile
import time

HOST = "127.0.0.1"
PATHS = ("/healthz", "/items")
STARTUP_TIMEOUT = 15.0
REQUEST_TIMEOUT = 5.0
STOP_TIMEOUT = 5.0
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Starts the service through its normal entry point (app.__main__.main), so an import or startup
# failure shows up, but makes it listen on 127.0.0.1 instead of every interface. Only smoke runs
# do this: python -m app itself is unchanged.
LOOPBACK_SERVICE = (
    "import app.__main__ as entry\n"
    "make_server = entry.make_server\n"
    "entry.make_server = lambda host, *args, **kwargs: make_server(%r, *args, **kwargs)\n"
    "entry.main()\n" % HOST
)


class SmokeFailure(Exception):
    """A step of the smoke test failed; the message says which and why."""


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def get(port, path, timeout=REQUEST_TIMEOUT):
    """Returns the status of GET path; raises OSError or http.client.HTTPException on failure."""
    conn = http.client.HTTPConnection(HOST, port, timeout=timeout)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        resp.read()
        return resp.status
    finally:
        conn.close()


def wait_until_up(proc, port, timeout):
    deadline = time.monotonic() + timeout
    last_error = None
    while True:
        code = proc.poll()
        if code is not None:
            raise SmokeFailure("startup: the service exited with code %d before it answered" % code)
        try:
            get(port, PATHS[0], timeout=1.0)
            return
        except (OSError, http.client.HTTPException) as err:
            last_error = err
        if time.monotonic() >= deadline:
            raise SmokeFailure("startup: the service did not answer on port %d within %.0f s (%s)"
                               % (port, timeout, last_error))
        time.sleep(0.1)


def check(port):
    for path in PATHS:
        try:
            status = get(port, path)
        except (OSError, http.client.HTTPException) as err:
            raise SmokeFailure("GET %s failed: %s" % (path, str(err) or type(err).__name__))
        if status != 200:
            raise SmokeFailure("GET %s answered %d, expected 200" % (path, status))


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def run(command=None, startup_timeout=STARTUP_TIMEOUT, out=None):
    """Runs the smoke test and returns the exit code.

    command defaults to the service's normal entry point, listening on 127.0.0.1 only.
    """
    out = out or sys.stdout
    command = command or [sys.executable, "-c", LOOPBACK_SERVICE]
    port = free_port()
    env = dict(os.environ, PORT=str(port))
    with tempfile.TemporaryFile() as log:
        try:
            proc = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log,  # nosec B603: fixed argument list, no shell
                                    stderr=subprocess.STDOUT)
        except OSError as err:
            print("smoke test failed: startup: could not start the service: %s" % err, file=out)
            return 1
        try:
            wait_until_up(proc, port, startup_timeout)
            check(port)
        except SmokeFailure as err:
            stop(proc)
            print("smoke test failed: %s" % err, file=out)
            log.seek(0)
            output = log.read().decode("utf-8", "replace").strip()
            if output:
                print("service output:\n" + output, file=out)
            return 1
        finally:
            stop(proc)
    print("smoke test ok", file=out)
    return 0


def main():
    sys.exit(run())


if __name__ == "__main__":
    main()
