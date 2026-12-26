"""One verified HTTPS availability request to the root of a public website."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
import http.client as http
from ipaddress import ip_address
import json
import ssl
import time

from analyzer.rules import analyze
from cloud_policy import BlockedTarget, RunBudget, cloud_target, require_public
from diagnostics._network import Deadline, SocketDeadline, open_connection
from diagnostics.models import CheckResult
from diagnostics.target import parse_target


class DestinationBusy(Exception):
    """Different hostnames may lead to the same address."""


def _query(host: str, kind: str, deadline: Deadline) -> dict:
    # Only the validated ASCII hostname goes to this fixed public DNS resolver.
    path = f"/resolve?name={host}&type={kind}&edns_client_subnet=0.0.0.0/0"
    with closing(http.HTTPSConnection("dns.google", timeout=deadline.remaining())) as resolver:
        resolver.connect()
        resolver.auto_open = False
        with SocketDeadline(resolver.sock, deadline):
            resolver.request("GET", path, headers={"Accept": "application/json"})
            with resolver.getresponse() as response:
                if response.status != 200:
                    raise ValueError("Resolver unavailable")
                raw = response.read(65537)
                if len(raw) > 65536:
                    raise ValueError("Oversized answer")
                deadline.remaining()
                return json.loads(raw)


def _resolve(host: str, deadline: Deadline) -> list[dict]:
    addresses = []
    # Two independent lookups share one time budget. Always validate both
    # answer sets before connecting, in A then AAAA order, even if AAAA wins.
    with ThreadPoolExecutor(max_workers=2) as pool:
        answers = [pool.submit(_query, host, kind, deadline) for kind in ("A", "AAAA")]
    for future, record_type, version in zip(answers, (1, 28), (4, 6)):
        reply = future.result()
        if (not isinstance(reply, dict) or reply.get("Status") != 0 or reply.get("TC") is not False
                or not isinstance(reply.get("Answer", []), list)):
            raise ValueError("Incomplete DNS answer")
        for answer in reply.get("Answer", []):
            if not isinstance(answer, dict):
                raise ValueError("Malformed DNS answer")
            if answer.get("type") == 5:  # CNAME. Never connect to an alias by name.
                continue
            raw = answer.get("data")
            if answer.get("type") != record_type or not isinstance(raw, str) or "%" in raw:
                raise ValueError("Unexpected DNS answer")
            address = ip_address(raw)
            if address.version != version:
                raise ValueError("Unexpected address family")
            addresses.append({"ip": str(address)})
    if not addresses:
        raise ValueError("No website address")
    require_public(addresses)
    deadline.remaining()
    return addresses


def _head(host: str, stream: ssl.SSLSocket, deadline: Deadline) -> int:
    # Supply the already verified TLS stream. Never reconnect by name, retry,
    # follow a redirect, pass through browser headers or read response bodies.
    with closing(http.HTTPConnection(host, 443)) as client:
        client.sock = stream
        client.auto_open = False
        stream.settimeout(deadline.remaining())
        guard = SocketDeadline(stream, deadline)
        try:
            with guard:
                client.request("HEAD", "/", headers={
                    "Host": host, "Connection": "close", "User-Agent": "Masarlens/1.0",
                })
                with client.getresponse() as response:
                    deadline.remaining()
                    return response.status
        except (OSError, http.HTTPException):
            if guard.expired:
                raise TimeoutError from None
            raise


def check_website(url: str, timeout: float, destinations: RunBudget) -> dict:
    """Collect four stages from one ordinary request. Keep infrastructure details private."""
    target = parse_target(cloud_target(url, (), True)[0])
    started_at = datetime.now(timezone.utc).isoformat()
    started = time.monotonic()
    stages = ("dns", "tcp", "tls", "http")
    checks = []
    try:
        deadline = Deadline(timeout)
        addresses = _resolve(target.host, deadline)
        checks.append(CheckResult("dns", "pass", deadline.elapsed_ms(), "Public hostname resolved",
                                  {"resolver": "Google Public DNS", "address_count": len(addresses),
                                   "ipv4_count": sum(":" not in item["ip"] for item in addresses),
                                   "ipv6_count": sum(":" in item["ip"] for item in addresses)}))
        selected = addresses[0]
        if not destinations.reserve(selected["ip"]):
            raise DestinationBusy
        deadline = Deadline(timeout)
        with open_connection(selected, 443, deadline) as connection:
            checks.append(CheckResult("tcp", "pass", deadline.elapsed_ms(), "Connected on port 443",
                                      {"port": 443, "connected": True}))
            deadline = Deadline(timeout)
            context = ssl.create_default_context()
            connection.settimeout(deadline.remaining())
            with context.wrap_socket(connection, server_hostname=target.host) as secure:
                checks.append(CheckResult("tls", "pass", deadline.elapsed_ms(), "Certificate verified",
                                          {"certificate_verified": True, "tls_version": secure.version(),
                                           "certificate_not_after": secure.getpeercert().get("notAfter")}))
                deadline = Deadline(timeout)
                status = _head(target.host, secure, deadline)
                checks.append(CheckResult("http", "pass", deadline.elapsed_ms(), f"HEAD / returned HTTP {status}",
                                          {"method": "HEAD", "status_code": status, "followed_redirects": False}))
    except BlockedTarget:
        raise
    except (OSError, ValueError, http.HTTPException, RecursionError) as error:
        name = stages[len(checks)]
        reason, summary = {
            "dns": ("resolution_error", "Public DNS lookup unsuccessful"),
            "tcp": ("connection_error", "Could not connect over HTTPS"),
            "tls": ("tls_error", "Could not establish verified TLS"),
            "http": ("response_error", "No valid HTTP response"),
        }[name]
        if isinstance(error, TimeoutError):
            reason, summary = "timeout", "Stage timed out"
        elif isinstance(error, ssl.SSLCertVerificationError):
            reason, summary = "certificate_verification_failed", "Certificate verification failed"
        checks.append(CheckResult(name, "fail", deadline.elapsed_ms(), summary, error=reason))
        for stage in stages[len(checks):]:
            checks.append(CheckResult(stage, "skipped", 0, "An earlier check failed."))

    findings = analyze(checks)
    finding = findings[0]
    if checks[0].status == "fail":
        finding["message"] = "Google Public DNS did not return a complete, usable result for this website."
        finding["next_step"] = "Check the spelling and try again later. A failed lookup alone cannot establish an outage."
    elif checks[1].status == "fail":
        finding["next_step"] = "Try the website in your browser. This check uses one address from the cloud server."
    elif checks[3].status == "fail":
        finding["next_step"] = "Try opening the homepage in your browser. Some sites block automated HEAD requests."
    elif checks[3].evidence.get("status_code") in (405, 501):
        finding.update(title="HEAD request unsupported", severity="warning",
                       message="The server responded but did not accept this type of availability check.",
                       next_step="Open the homepage in your browser to check whether it loads normally.")
    return {
        "schema_version": 1, "scope": "public_https", "started_at": started_at,
        "duration_ms": round((time.monotonic() - started) * 1000, 2),
        "target": {"host": target.host, "url": target.display_url, "scheme": "https",
                   "port": 443, "query_redacted": False},
        "timeout_seconds_per_stage": timeout,
        "outcome": "ok" if finding["severity"] == "info" else "attention",
        "checks": [check.to_dict() for check in checks], "findings": findings,
        "limitations": [
            "Measured from the hosting server.",
            "Public DNS via Google. One address, one verified HTTPS connection and one HEAD request to /.",
            "Redirects, page contents, other addresses and browser behavior are outside this check.",
        ],
    }
