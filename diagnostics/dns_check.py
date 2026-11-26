"""Resolve a website's name using the computer's configured resolver."""

from __future__ import annotations

import ipaddress
import json
from pathlib import Path
import socket
import subprocess
import sys

from diagnostics._network import Deadline
from diagnostics.models import CheckResult, Target


def _resolve(host: str, port: int) -> dict:
    """The worker runs in a disposable process so name lookup can be timed out."""
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        not_found_codes = {socket.EAI_NONAME, getattr(socket, "EAI_NODATA", -5)}
        return {
            "addresses": [],
            "error": "name_not_found" if exc.errno in not_found_codes else "resolution_error",
            "resolver_error_code": exc.errno,
        }
    addresses: list[dict] = []
    seen: set[str] = set()
    for family, _kind, _protocol, _name, sockaddr in records:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        ip = sockaddr[0]
        if ip not in seen:
            seen.add(ip)
            addresses.append({"ip": ip, "family": "IPv6" if family == socket.AF_INET6 else "IPv4"})
    return {"addresses": addresses, "error": None if addresses else "resolution_error"}


def check_dns(target: Target, timeout: float) -> CheckResult:
    """Return IPv4/IPv6 addresses; an IP literal does not require DNS."""
    deadline = Deadline(timeout)
    try:
        literal = ipaddress.ip_address(target.host)
    except ValueError:
        literal = None
    if literal is not None:
        return CheckResult(
            "dns", "pass", deadline.elapsed_ms(),
            "The target is an IP address; no DNS lookup was needed.",
            {"addresses": [{"ip": str(literal), "family": f"IPv{literal.version}"}],
             "source": "ip_literal"},
        )

    # No shell is used. Arguments are separate, and the worker's only action is
    # a hostname lookup. subprocess.run terminates the worker on timeout.
    worker = (
        "import json, sys; from diagnostics.dns_check import _resolve; "
        "print(json.dumps(_resolve(sys.argv[1], int(sys.argv[2]))))"
    )
    try:
        completed = subprocess.run(
            [sys.executable, "-c", worker, target.host, str(target.port)],
            cwd=Path(__file__).resolve().parent.parent,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=deadline.remaining(), check=False,
        )
        if completed.returncode != 0:
            return CheckResult(
                "dns", "fail", deadline.elapsed_ms(),
                "The local name-resolution worker could not complete.",
                {"addresses": [], "source": "system_resolver", "worker_exit_code": completed.returncode},
                "resolver_worker_error",
            )
        result = json.loads(completed.stdout)
        evidence = {"addresses": result["addresses"], "source": "system_resolver"}
        if "resolver_error_code" in result:
            evidence["resolver_error_code"] = result["resolver_error_code"]
        error = result.get("error")
        return CheckResult(
            "dns", "fail" if error else "pass", deadline.elapsed_ms(),
            "The system resolver did not return an address for this hostname."
            if error else f"The system resolver returned {len(result['addresses'])} address(es).",
            evidence, error,
        )
    except (subprocess.TimeoutExpired, TimeoutError):
        return CheckResult(
            "dns", "fail", deadline.elapsed_ms(), "Name resolution reached its time limit.",
            {"addresses": [], "source": "system_resolver"}, "timeout",
        )
    except (OSError, ValueError, KeyError, TypeError):
        return CheckResult(
            "dns", "fail", deadline.elapsed_ms(),
            "The local name-resolution worker could not produce a usable result.",
            {"addresses": [], "source": "system_resolver"}, "resolver_worker_error",
        )
