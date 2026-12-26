"""Run the local dashboard with python dashboard.py (Python 3.11+)."""

import sys

if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is required. See docs/WINDOWS_SETUP.md.")

import argparse
import json
import secrets
import threading
import webbrowser
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from diagnostics.runner import run_diagnostics
from lab.server import LabHandler, LabServer
from lab.samples import demo_reports

LOOPBACK = "127.0.0.1"
WEB = Path(__file__).resolve().parent / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/timing.js": ("timing.js", "text/javascript"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
    "/signal-v1.mp4": ("signal-v1.mp4", "video/mp4"),
    "/signal-poster.webp": ("signal-poster.webp", "image/webp"),
    "/http-code.png": ("http-code.png", "image/png"),
}
MAX_BODY = 32_768


class DashboardServer(ThreadingHTTPServer):
    """One diagnostic at a time, while the UI remains responsive."""

    def __init__(self, port, lab_port):
        super().__init__((LOOPBACK, port), DashboardHandler)
        self.authority = f"{LOOPBACK}:{self.server_port}"
        self.origin = "http://" + self.authority
        self.lab_port = lab_port
        self.lab_url = f"http://{LOOPBACK}:{lab_port}"
        self.token = secrets.token_urlsafe(32)
        self.busy = threading.Lock()


class DashboardHandler(BaseHTTPRequestHandler):
    server: DashboardServer
    timeout = 8

    def log_message(self, *args):
        # Never log targets, query strings or request bodies.
        pass

    def _send(self, code, content, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind if kind.startswith(("video/", "image/")) else kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
                         "object-src 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(content)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, allow_nan=False).encode(), "application/json")

    def _error(self, code, message):
        self._json(code, {"error": message})

    def _local(self):
        return self.headers.get_all("Host") == [self.server.authority]

    def do_GET(self):
        if not self._local():
            return self._error(403, "Open the local address printed in the terminal.")
        if self.path == "/api/config":
            return self._json(200, {
                "lab": self.server.lab_url,
                "token": self.server.token,
                "demos": demo_reports(),
            })
        if self.path not in ASSETS:
            return self._error(404, "Page not found.")
        name, kind = ASSETS[self.path]
        try:
            data = (WEB / name).read_bytes()
        except OSError:
            return self._error(500, "Missing dashboard files. Extract the entire ZIP.")
        self._send(200, data, kind)

    def do_POST(self):
        if self.path != "/api/run":
            return self._error(404, "Page not found.")
        if (not self._local()
                or self.headers.get_all("Origin") != [self.server.origin]
                or self.headers.get_all("X-Dashboard-Token") != [self.server.token]):
            return self._error(403, "Refresh the dashboard at the address in the terminal.")
        if self.headers.get_content_type() != "application/json":
            return self._error(415, "Expected JSON input.")
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 5
                or int(lengths[0]) > MAX_BODY):
            return self._error(400, "Missing or invalid request length.")
        try:
            data = json.loads(self.rfile.read(int(lengths[0])).decode("utf-8"))
        except (ValueError, RecursionError, TimeoutError):
            return self._error(400, "Invalid or incomplete JSON request.")
        if not isinstance(data, dict) or set(data) != {"target", "timeout"}:
            return self._error(400, "Provide one target and a timeout.")
        target, timeout = data["target"], data["timeout"]
        if not isinstance(target, str) or not target.strip() or len(target) > 4096:
            return self._error(400, "Enter one hostname or URL up to 4096 characters.")
        if type(timeout) not in (int, float) or not 0 < timeout <= 30:
            return self._error(400, "Choose a timeout above 0 and up to 30 seconds.")
        if not self.server.busy.acquire(blocking=False):
            return self._error(409, "Another test is running. Wait for it to finish and retry.")
        try:
            report = run_diagnostics(target.strip(), timeout)
            target_info = report["target"]
            address = report["checks"][1]["evidence"].get("selected_address", {})
            is_lab = (target_info["scheme"] == "http"
                      and target_info["port"] == self.server.lab_port
                      and (target_info["host"] == LOOPBACK or address.get("ip") == LOOPBACK))
            report["source"] = "local_lab" if is_lab else "live"
        except ValueError as exc:
            return self._error(400, str(exc))
        except Exception:
            return self._error(500, "The diagnostic could not finish. Try the local lab or run the tests.")
        finally:
            self.server.busy.release()
        self._json(200, report)


@contextmanager
def dashboard(port=0):
    """Start a private instance of the project's HTTP lab alongside the UI."""
    with LabServer((LOOPBACK, 0), LabHandler) as lab:
        with DashboardServer(port, lab.server_port) as app:
            thread = threading.Thread(target=lab.serve_forever, args=(0.1,), daemon=True)
            thread.start()
            try:
                yield app
            finally:
                lab.shutdown()
                thread.join(timeout=2)


def main():
    parser = argparse.ArgumentParser(description="Start the local Masarlens dashboard.")
    parser.add_argument("--port", type=int, default=0, help="Dashboard port (default: select a free port)")
    parser.add_argument("--no-browser", action="store_true", help="Print the URL without opening a browser")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Use a port between 0 and 65535.")
    try:
        with dashboard(args.port) as app:
            print(f"Masarlens Dashboard: {app.origin}/\nLocal lab: {app.lab_url}/", flush=True)
            print("Keep this window open. Press Ctrl+C to stop both services.", flush=True)
            if not args.no_browser:
                threading.Thread(target=webbrowser.open, args=(app.origin + "/",), daemon=True).start()
            app.serve_forever(poll_interval=0.15)
    except KeyboardInterrupt:
        print("\nMasarlens dashboard stopped.")
    except OSError as exc:
        parser.exit(2, f"Could not start the local dashboard: {exc}\nTry --port 0.\n")


if __name__ == "__main__":
    main()
