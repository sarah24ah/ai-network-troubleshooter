"""Run checks in dependency order and assemble a versioned evidence report."""

import math
import platform
import time
from collections.abc import Callable
from datetime import datetime, timezone

from analyzer.rules import analyze
from diagnostics.dns_check import check_dns
from diagnostics.http_check import check_http
from diagnostics.models import CheckResult
from diagnostics.target import parse_target
from diagnostics.tcp_check import check_tcp
from diagnostics.tls_check import check_tls


def _skipped(name: str, reason: str) -> CheckResult:
    return CheckResult(name, "skipped", 0.0, reason, {"reason": reason})


def run_diagnostics(
    url: str, timeout: float = 5.0, *,
    address_policy: Callable[[list[dict]], None] | None = None,
) -> dict:
    """Measure one target from this computer. Each stage gets its own budget."""
    if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 30:
        raise ValueError("Timeout must be a finite number greater than 0 and at most 30 seconds.")
    target = parse_target(url)
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.monotonic()
    dns = check_dns(target, timeout)
    checks = [dns]
    if dns.status == "pass":
        addresses = dns.evidence.get("addresses", [])
        if address_policy is not None:
            # Check the exact candidate set before opening even the first socket.
            address_policy(addresses)
        tcp = check_tcp(target, addresses, timeout)
    else:
        tcp = _skipped("tcp", "No usable addresses were obtained during name resolution.")
    checks.append(tcp)
    address = tcp.evidence.get("selected_address") if tcp.status == "pass" else None

    if target.scheme == "http":
        tls = _skipped("tls", "TLS is not used for an http:// target.")
    elif address:
        tls = check_tls(target, address, timeout)
    else:
        tls = _skipped("tls", "TCP did not establish a connection to a target address.")
    checks.append(tls)

    if not address:
        http = _skipped("http", "No successful TCP target is available.")
    elif target.scheme == "https" and tls.status != "pass":
        http = _skipped("http", "The TLS stage did not establish a verified connection.")
    else:
        http = check_http(target, address, timeout)
    checks.append(http)
    findings = analyze(checks)
    attention = any(check.status == "fail" for check in checks) or any(
        finding["severity"] in {"warning", "error"} for finding in findings
    )
    return {
        "schema_version": 1,
        "started_at": started_at,
        "duration_ms": round((time.monotonic() - started) * 1000, 2),
        "target": {
            "url": target.display_url, "host": target.host,
            "scheme": target.scheme, "port": target.port,
            "query_redacted": "?" in target.request_path,
        },
        "collector": {"os": platform.system(), "python": platform.python_version(), "connection_mode": "direct"},
        "timeout_seconds_per_stage": timeout,
        "outcome": "attention" if attention else "ok",
        "checks": [check.to_dict() for check in checks],
        "findings": findings,
        "limitations": [
            "Results describe the computer running this program at the recorded time.",
            "Stages use separate connections; later checks reuse the IP selected by TCP.",
            "Only one HTTP request is sent. Redirects, bodies, page scripts, and subresources are not evaluated.",
            "Connections are direct; browser proxy settings, cookies, and authentication are not reproduced.",
            "Query strings are redacted and fragments omitted; URL paths and hostnames may still be sensitive.",
        ],
    }
