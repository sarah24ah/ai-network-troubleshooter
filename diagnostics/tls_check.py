"""Validate TLS with the original hostname and the selected network address."""

from __future__ import annotations

import ssl

from diagnostics._network import Deadline, connection_error, open_connection
from diagnostics.models import CheckResult, Target


def check_tls(target: Target, address: dict, timeout: float) -> CheckResult:
    """Verify the certificate chain and hostname; never disable verification."""
    deadline = Deadline(timeout)
    if target.scheme != "https":
        return CheckResult("tls", "skipped", 0.0, "TLS is not used for an HTTP URL.", {})
    evidence = {
        "address": dict(address), "hostname": target.host,
        "connection": "new_connection_to_selected_address",
    }
    phase = "connect"
    try:
        context = ssl.create_default_context()
        with open_connection(address, target.port, deadline) as raw:
            phase = "tls_handshake"
            raw.settimeout(deadline.remaining())
            with context.wrap_socket(raw, server_hostname=target.host) as secure:
                certificate = secure.getpeercert()
                evidence.update({
                    "certificate_verified": True,
                    "tls_version": secure.version(),
                    "cipher": secure.cipher()[0] if secure.cipher() else None,
                    "certificate_not_before": certificate.get("notBefore"),
                    "certificate_not_after": certificate.get("notAfter"),
                })
        return CheckResult(
            "tls", "pass", deadline.elapsed_ms(),
            "TLS completed and Python accepted the certificate chain and hostname.", evidence,
        )
    except ssl.SSLCertVerificationError as exc:
        evidence.update({
            "failure_phase": phase,
            "verify_code": getattr(exc, "verify_code", None),
            "verification_message": getattr(exc, "verify_message", "Certificate verification failed."),
        })
        return CheckResult(
            "tls", "fail", deadline.elapsed_ms(),
            "Certificate verification failed for this connection.", evidence,
            "certificate_verification_failed",
        )
    except ssl.SSLError:
        evidence["failure_phase"] = phase
        return CheckResult(
            "tls", "fail", deadline.elapsed_ms(),
            "A TLS protocol error prevented the handshake from completing.", evidence,
            "tls_error",
        )
    except OSError as exc:
        evidence["failure_phase"] = phase
        error = connection_error(exc)
        summary = "The TLS check reached its time limit." if error == "timeout" else (
            "The connection failed while running the TLS check."
        )
        return CheckResult("tls", "fail", deadline.elapsed_ms(), summary, evidence, error)
