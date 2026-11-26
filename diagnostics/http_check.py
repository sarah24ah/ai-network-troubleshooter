"""Request response headers from the selected address without following redirects."""

from __future__ import annotations

import http.client
import ssl

from diagnostics._network import Deadline, SocketDeadline, connection_error, open_connection
from diagnostics.models import CheckResult, Target


def check_http(target: Target, address: dict, timeout: float) -> CheckResult:
    """Send one GET and record the status; a 404 is still an HTTP response.

    This stage reconnects to the same IP chosen by the TCP check. For HTTPS it
    independently verifies TLS again, so a change between stages is observable.
    """
    deadline = Deadline(timeout)
    evidence = {
        "address": dict(address), "method": "GET", "redirects_followed": False,
        "response_body_read": False, "connection": "new_connection_to_selected_address",
        "proxy_used": False,
    }
    transport = None
    client = None
    guard = None
    phase = "connect"
    try:
        transport = open_connection(address, target.port, deadline)
        if target.scheme == "https":
            phase = "tls_handshake"
            context = ssl.create_default_context()
            transport.settimeout(deadline.remaining())
            transport = context.wrap_socket(transport, server_hostname=target.host)
        transport.settimeout(deadline.remaining())
        client = http.client.HTTPConnection(target.host, target.port, timeout=deadline.remaining())
        # Supplying our socket keeps DNS, TCP, TLS, and HTTP on the same selected
        # address while the Host header and TLS SNI retain the website's name.
        client.sock = transport
        guard = SocketDeadline(transport, deadline)
        with guard:
            phase = "http_response"
            client.request("GET", target.request_path, headers={
                "Host": target.authority,
                "User-Agent": "AI-Network-Troubleshooter/0.1",
                "Accept": "*/*",
                "Connection": "close",
            })
            response = client.getresponse()
            try:
                deadline.remaining()
                evidence["status_code"] = response.status
                evidence["http_version"] = {10: "1.0", 11: "1.1"}.get(response.version, str(response.version))
                evidence["is_redirect"] = 300 <= response.status < 400
            finally:
                response.close()
        return CheckResult(
            "http", "pass", deadline.elapsed_ms(),
            f"The server returned HTTP {evidence['status_code']}; response content was not checked.",
            evidence,
        )
    except ssl.SSLCertVerificationError as exc:
        evidence.update({
            "failure_phase": phase,
            "verify_code": getattr(exc, "verify_code", None),
            "verification_message": getattr(exc, "verify_message", "Certificate verification failed."),
        })
        return CheckResult(
            "http", "fail", deadline.elapsed_ms(),
            "Certificate verification failed on the HTTP stage's new connection.", evidence,
            "certificate_verification_failed",
        )
    except ssl.SSLError:
        evidence["failure_phase"] = phase
        return CheckResult(
            "http", "fail", deadline.elapsed_ms(),
            "TLS failed on the HTTP stage's new connection.", evidence, "tls_error",
        )
    except (OSError, http.client.HTTPException) as exc:
        evidence["failure_phase"] = phase
        timed_out = (guard is not None and guard.expired) or isinstance(exc, TimeoutError)
        error = "timeout" if timed_out else (
            connection_error(exc) if isinstance(exc, OSError) else "http_error"
        )
        summary = "The HTTP check reached its time limit." if error == "timeout" else (
            "No complete HTTP response headers were received."
        )
        return CheckResult("http", "fail", deadline.elapsed_ms(), summary, evidence, error)
    finally:
        if client is not None:
            client.close()
        if transport is not None:
            transport.close()
