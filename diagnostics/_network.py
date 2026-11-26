"""Small, shared helpers for bounded connections to an already resolved address."""

from __future__ import annotations

import errno
import ipaddress
import math
import socket
import threading
import time


class Deadline:
    """Share one time budget across the operations in a diagnostic stage."""

    def __init__(self, timeout: float) -> None:
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Timeout must be a positive, finite number.")
        self.started = time.monotonic()
        self.expires = self.started + timeout

    def remaining(self) -> float:
        remaining = self.expires - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("The diagnostic stage reached its time limit.")
        return remaining

    def elapsed_ms(self) -> float:
        return round((time.monotonic() - self.started) * 1000, 2)


def open_connection(address: dict, port: int, deadline: Deadline) -> socket.socket:
    """Connect to an IP literal, without doing another hostname lookup."""
    ip = ipaddress.ip_address(address["ip"])
    family = socket.AF_INET6 if ip.version == 6 else socket.AF_INET
    endpoint = (str(ip), port, 0, 0) if ip.version == 6 else (str(ip), port)
    connection = socket.socket(family, socket.SOCK_STREAM)
    try:
        connection.settimeout(deadline.remaining())
        connection.connect(endpoint)
        return connection
    except BaseException:
        connection.close()
        raise


def connection_error(exc: OSError) -> str:
    """Describe the observed failure without inferring a firewall or ISP fault."""
    code = getattr(exc, "winerror", None) or getattr(exc, "errno", None)
    if isinstance(exc, TimeoutError) or code in {errno.ETIMEDOUT, 10060}:
        return "timeout"
    if isinstance(exc, ConnectionRefusedError) or code in {errno.ECONNREFUSED, 10061}:
        return "refused"
    if code in {errno.ENETUNREACH, errno.EHOSTUNREACH, 10051, 10065}:
        return "unreachable"
    return "connection_error"


class SocketDeadline:
    """Interrupt a read at the stage deadline, including slowly arriving headers.

    A socket timeout alone resets on each successful read. This guard also caps
    the complete HTTP operation. It only closes this diagnostic's own socket.
    """

    def __init__(self, connection: socket.socket, deadline: Deadline) -> None:
        self.connection = connection
        self.deadline = deadline
        self.expired = False
        self._timer: threading.Timer | None = None

    def _expire(self) -> None:
        self.expired = True
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def __enter__(self) -> SocketDeadline:
        self._timer = threading.Timer(self.deadline.remaining(), self._expire)
        self._timer.daemon = True
        self._timer.start()
        return self

    def __exit__(self, *_args: object) -> None:
        if self._timer is not None:
            self._timer.cancel()
