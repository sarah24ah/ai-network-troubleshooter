"""Shared loopback-only test services."""

from contextlib import contextmanager
from threading import Thread

from lab.server import LabHandler, LabServer


@contextmanager
def local_http_server(handler=LabHandler, *, slow_delay=0.3):
    server = LabServer(("127.0.0.1", 0), handler)
    server.slow_delay = slow_delay
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def url_for(server, path="/"):
    return f"http://127.0.0.1:{server.server_port}{path}"
