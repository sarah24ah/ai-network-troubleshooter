"""Check a single service port on a bounded number of resolved addresses."""

from __future__ import annotations

import time

from diagnostics._network import Deadline, connection_error, open_connection
from diagnostics.models import CheckResult, Target

MAX_ADDRESSES = 8


def check_tcp(target: Target, addresses: list[dict], timeout: float) -> CheckResult:
    """Stop at the first successful address; do not scan other service ports."""
    deadline = Deadline(timeout)
    attempts: list[dict] = []
    evidence = {
        "port": target.port, "attempts": attempts,
        "address_limit": MAX_ADDRESSES, "resolved_address_count": len(addresses),
    }
    for address in addresses[:MAX_ADDRESSES]:
        started = time.monotonic()
        try:
            with open_connection(address, target.port, deadline):
                attempts.append({
                    **address, "status": "pass",
                    "duration_ms": round((time.monotonic() - started) * 1000, 2),
                })
            evidence["selected_address"] = dict(address)
            evidence["untested_address_count"] = len(addresses) - len(attempts)
            return CheckResult(
                "tcp", "pass", deadline.elapsed_ms(),
                f"A TCP connection opened to {address['ip']} on port {target.port}.", evidence,
            )
        except OSError as exc:
            error = connection_error(exc)
            attempts.append({
                **address, "status": "fail", "error": error,
                "duration_ms": round((time.monotonic() - started) * 1000, 2),
            })
            try:
                deadline.remaining()
            except TimeoutError:
                break
    evidence["untested_address_count"] = len(addresses) - len(attempts)
    errors = {attempt["error"] for attempt in attempts}
    error = errors.pop() if len(errors) == 1 else "connection_error"
    summary = "No TCP connection opened to the addresses tested within the time budget."
    if error == "refused":
        summary = "The TCP connection was refused by each address tested."
    elif error == "timeout":
        summary = "The TCP connection attempt reached its time limit."
    return CheckResult("tcp", "fail", deadline.elapsed_ms(), summary, evidence, error)
