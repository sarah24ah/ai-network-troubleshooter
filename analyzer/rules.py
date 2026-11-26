"""Explain observations without claiming a root cause the checks cannot prove."""

from diagnostics.models import CheckResult


def analyze(checks: list[CheckResult]) -> list[dict]:
    """Return findings linked to the check that supplied their evidence."""
    findings = []

    def add(code: str, severity: str, message: str, check: str, next_step: str) -> None:
        findings.append({
            "code": code, "severity": severity, "message": message,
            "evidence_ids": [check], "next_step": next_step,
        })

    by_name = {check.name: check for check in checks}
    dns = by_name.get("dns")
    tcp = by_name.get("tcp")
    tls = by_name.get("tls")
    http = by_name.get("http")

    if dns and dns.status == "fail":
        if dns.error == "resolver_worker_error":
            add("dns_worker_error", "error", "The local name-resolution worker could not run or return a usable result.", "dns",
                "Check the Python installation and project files. This is a local diagnostic failure and does not establish a DNS fault.")
        elif dns.error == "timeout":
            add("dns_timeout", "error", "Name resolution did not finish within the time limit.", "dns",
                "Check the configured resolver and compare a known working hostname. A timeout alone does not identify the cause.")
        else:
            add("dns_resolution_failed", "error", "The system resolver could not return usable addresses for this hostname.", "dns",
                "Verify the hostname spelling, then inspect the DNS response and local resolver configuration.")
        return findings

    if tcp and tcp.status == "fail":
        if tcp.error == "refused":
            add("tcp_refused", "error", "The tested TCP connection attempts were refused.", "tcp",
                "Check the target port and whether the service is listening. A host or network policy may also actively reject a connection.")
        elif tcp.error == "timeout":
            add("tcp_timeout", "error", "No tested address accepted a TCP connection within the time limit.", "tcp",
                "Compare reachability from another authorized location and inspect server or firewall logs. A timeout does not prove a firewall fault.")
        else:
            add("tcp_connection_failed", "error", "The TCP checks did not establish a connection to the target port.", "tcp",
                "Review the per-address errors, local route, selected port, and service availability.")
        return findings

    if tls and tls.status == "fail":
        if tls.error == "certificate_verification_failed":
            add("tls_certificate_invalid", "error", "Python could not verify the server certificate for the requested hostname.", "tls",
                "Inspect the certificate error, system clock, hostname, and trust chain. Keep certificate verification enabled.")
        elif tls.error == "timeout":
            add("tls_timeout", "error", "The TLS stage did not complete within its time limit.", "tls",
                "Inspect server TLS logs and repeat the check. TCP success alone does not guarantee a TLS handshake will finish.")
        else:
            add("tls_handshake_failed", "error", "The TLS stage could not establish a verified HTTPS connection.", "tls",
                "Review the recorded error and confirm that the selected port actually serves HTTPS.")
        return findings

    if http and http.status == "fail":
        if http.error == "certificate_verification_failed":
            add("http_tls_verification_failed", "error", "Certificate verification failed on the HTTP stage's new connection.", "http",
                "Compare the TLS and HTTP stage evidence. They use separate connections, so intermittent or inconsistent server behavior is possible.")
        elif http.error == "timeout":
            add("http_timeout", "error", "The HTTP stage did not receive complete response headers within its time limit.", "http",
                "Inspect server and application logs, then repeat the request. Earlier checks used separate connections.")
        else:
            add("http_request_failed", "error", "The HTTP stage did not receive a valid response.", "http",
                "Review the HTTP-stage error and server logs. Earlier TCP or TLS success does not prove this later request succeeded.")
        return findings

    if http and http.status == "pass":
        status = http.evidence.get("status_code")
        if isinstance(status, int) and 200 <= status < 300:
            add("http_success", "info", f"The server returned HTTP {status} during this check.", "http",
                "If the browser still fails, compare its proxy, authentication, and certificate settings. Page rendering and subresources were not tested.")
        elif isinstance(status, int) and 300 <= status < 400:
            add("http_redirect", "info", f"The server returned HTTP {status}. Redirects were not followed.", "http",
                "Review the redirect destination in your browser or server configuration and test that destination separately.")
        elif status == 404:
            add("http_not_found", "warning", "The HTTP server responded with 404; the requested resource was not found.", "http",
                "Check the URL path and server routing. This response is evidence of HTTP reachability, not a DNS or TCP failure.")
        elif status in {401, 403}:
            add("http_access_denied", "warning", f"The HTTP server responded with {status}; access was not granted.", "http",
                "Check the service's authentication and access policy. This tool does not send browser cookies or login credentials.")
        elif isinstance(status, int) and 500 <= status < 600:
            add("http_server_error", "warning", f"The HTTP server or intermediary returned {status}.", "http",
                "Inspect application, upstream, or gateway logs. The response alone does not identify the failing component.")
        elif isinstance(status, int) and 400 <= status < 500:
            add("http_client_error", "warning", f"The HTTP server responded with {status}.", "http",
                "Check the request and the service's documented meaning for this status code.")
        else:
            add("http_unexpected_status", "warning", f"The server returned an unexpected HTTP status: {status}.", "http",
                "Inspect the service's HTTP behavior and compare a browser request.")
    else:
        add("insufficient_evidence", "warning", "There is not enough evidence to assess the HTTP request.", "http",
            "Review skipped checks and repeat a complete diagnostic session.")
    return findings
