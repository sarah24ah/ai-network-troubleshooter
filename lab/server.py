"""Run the Masarlens HTTP lab on this computer only. The lab serves no files."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time
from urllib.parse import urlsplit


class LabServer(ThreadingHTTPServer):
    """Keep slow requests from preventing shutdown of the local lab."""

    daemon_threads = True
    block_on_close = False
    slow_delay = 2.0


class LabHandler(BaseHTTPRequestHandler):
    """Return predictable responses for a handful of diagnostic scenarios."""

    server_version = "MasarlensLab/1.0"
    sys_version = ""

    def handle(self) -> None:
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            # TCP and TLS checks intentionally close before sending HTTP.
            pass

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        status = 200
        body = b"The local lab service is working.\n"
        if path == "/missing":
            status, body = 404, b"This page is deliberately missing.\n"
        elif path == "/error":
            status, body = 503, b"The lab service is deliberately unavailable.\n"
        elif path == "/redirect":
            status, body = 302, b"This response redirects to the lab home page.\n"
        elif path == "/slow":
            time.sleep(self.server.slow_delay)
            body = b"The lab deliberately delayed these response headers.\n"
        elif path != "/":
            status, body = 404, b"Unknown lab path.\n"

        try:
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            if path == "/redirect":
                self.send_header("Location", "/")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError):
            # A timed-out client or a diagnostic that reads headers only may close.
            pass

    def log_message(self, format: str, *args: object) -> None:
        # Do not log request paths, which can contain private query values.
        return


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Port must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("Port must be between 1 and 65535.")
    return port


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=_port, default=8000)
    args = parser.parse_args()
    try:
        server = LabServer(("127.0.0.1", args.port), LabHandler)
    except OSError as exc:
        parser.exit(2, f"Cannot start the local lab: {exc}\nTry a different --port.\n")
    with server:
        print(f"Masarlens local lab: http://127.0.0.1:{args.port}")
        print("Paths: / (200), /missing (404), /error (503), /redirect (302), /slow (2-second delay)")
        print("Press Ctrl+C to stop. This server accepts connections from this computer only.")
        try:
            server.serve_forever(poll_interval=0.1)
        except KeyboardInterrupt:
            print("\nLocal lab stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
