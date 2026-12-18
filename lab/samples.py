"""Synthetic examples for the UI. No resolver, socket or diagnostic runner calls."""

from analyzer.rules import analyze
from diagnostics.models import CheckResult


def _sample(scenario, failure=None, status=200):
    host = "portal.example.test"
    address = {"ip": "192.0.2.42", "family": "IPv4"}
    stages = [
        ("dns", 18, "The example resolver returned one IPv4 address.",
         {"addresses": [address], "source": "simulated"}),
        ("tcp", 32, "A connection opened to the example service on port 443.",
         {"port": 443, "selected_address": address, "attempts": [{**address, "status": "pass"}]}),
        ("tls", 57, "The example certificate passed verification.",
         {"tls_version": "TLSv1.3", "certificate_verified": True, "hostname": host}),
        ("http", 61, f"The example server returned HTTP {status}.",
         {"status_code": status, "method": "GET", "redirects_followed": False}),
    ]
    errors = {
        "dns": ("name_not_found", "The resolver returned no addresses.", {"addresses": []}),
        "tcp": ("refused", "The connection was refused.",
                {"port": 443, "attempts": [{**address, "status": "fail", "error": "refused"}]}),
        "tls": ("certificate_verification_failed", "The certificate has expired.",
                {"verification_message": "Certificate has expired", "hostname": host}),
    }
    checks = []
    for name, duration, summary, evidence in stages:
        if name == failure:
            error, message, details = errors[name]
            checks.append(CheckResult(name, "fail", duration, message, details, error))
        elif checks and checks[-1].status != "pass":
            checks.append(CheckResult(name, "skipped", 0, f"The {failure.upper()} check failed."))
        else:
            checks.append(CheckResult(name, "pass", duration, summary, evidence))
    findings = analyze(checks)
    return {
        "source": "demo", "scenario": scenario, "started_at": None,
        "target": {"url": f"https://{host}/", "scheme": "https", "host": host, "port": 443},
        "duration_ms": sum(c.duration_ms for c in checks),
        "outcome": "attention" if any(f["severity"] != "info" for f in findings) else "ok",
        "checks": [c.to_dict() for c in checks], "findings": findings,
        "limitations": ["Simulated example only. No network measurements were made."],
    }


def demo_reports():
    return [
        _sample("Service unavailable (HTTP 503)", status=503),
        _sample("Healthy website (HTTP 200)"),
        _sample("Hostname lookup failed", failure="dns"),
        _sample("Connection refused", failure="tcp"),
        _sample("Expired certificate", failure="tls"),
        _sample("Missing page (HTTP 404)", status=404),
    ]
