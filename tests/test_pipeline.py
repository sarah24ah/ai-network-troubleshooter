"""Check useful outcomes and dependency handling in complete diagnostic runs."""

import json
import socket
import unittest
from unittest.mock import patch

from diagnostics.models import CheckResult
from diagnostics.runner import run_diagnostics
from tests.support import local_http_server, url_for


def checks_by_name(report):
    return {check["name"]: check for check in report["checks"]}


class PipelineTests(unittest.TestCase):
    def test_healthy_service_has_serializable_evidence(self):
        with local_http_server() as server:
            report = run_diagnostics(url_for(server), timeout=1)
        self.assertEqual(report["outcome"], "ok")
        self.assertIn("schema_version", report)
        checks = checks_by_name(report)
        self.assertEqual(checks["dns"]["status"], "pass")
        self.assertEqual(checks["tcp"]["status"], "pass")
        self.assertEqual(checks["tls"]["status"], "skipped")
        self.assertEqual(checks["http"]["evidence"]["status_code"], 200)
        self.assertIsInstance(json.loads(json.dumps(report)), dict)

    def test_http_404_requires_attention_but_keeps_connectivity_evidence(self):
        with local_http_server() as server:
            report = run_diagnostics(url_for(server, "/missing"), timeout=1)
        self.assertEqual(report["outcome"], "attention")
        checks = checks_by_name(report)
        self.assertEqual(checks["tcp"]["status"], "pass")
        self.assertEqual(checks["http"]["status"], "pass")
        self.assertEqual(checks["http"]["evidence"]["status_code"], 404)

    def test_query_values_and_fragment_do_not_leak_to_report(self):
        with local_http_server() as server:
            report = run_diagnostics(url_for(server, "/?token=my-private-token#my-private-fragment"), timeout=1)
        serialized = json.dumps(report)
        self.assertNotIn("my-private-token", serialized)
        self.assertNotIn("my-private-fragment", serialized)

    def test_dns_failure_skips_dependent_checks(self):
        failure = CheckResult("dns", "fail", 1, "Resolution failed.", {"addresses": []}, "name_not_found")
        with patch("diagnostics.runner.check_dns", return_value=failure), patch("diagnostics.runner.check_tcp") as tcp:
            report = run_diagnostics("https://missing.test/", timeout=1)
        tcp.assert_not_called()
        self.assertEqual(report["outcome"], "attention")
        checks = checks_by_name(report)
        self.assertEqual(checks["dns"]["status"], "fail")
        for name in ["tcp", "tls", "http"]:
            self.assertEqual(checks[name]["status"], "skipped")

    def test_tcp_refusal_skips_later_checks(self):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
            report = run_diagnostics(f"http://127.0.0.1:{port}/", timeout=1)
        checks = checks_by_name(report)
        self.assertEqual(checks["tcp"]["error"], "refused")
        self.assertEqual(checks["http"]["status"], "skipped")
        self.assertEqual(report["outcome"], "attention")

    def test_tls_failure_prevents_http_request(self):
        tcp = CheckResult("tcp", "pass", 1, "Connected.", {"selected_address": {"ip": "127.0.0.1", "family": "IPv4"}})
        tls = CheckResult("tls", "fail", 1, "Certificate validation failed.", {}, "certificate_verification_failed")
        with patch("diagnostics.runner.check_tcp", return_value=tcp), patch("diagnostics.runner.check_tls", return_value=tls), patch("diagnostics.runner.check_http") as http:
            report = run_diagnostics("https://127.0.0.1/", timeout=1)
        http.assert_not_called()
        self.assertEqual(checks_by_name(report)["http"]["status"], "skipped")

    def test_findings_reference_checks_in_the_report(self):
        with local_http_server() as server:
            report = run_diagnostics(url_for(server, "/error"), timeout=1)
        check_names = set(checks_by_name(report))
        self.assertTrue(report["findings"])
        for finding in report["findings"]:
            self.assertTrue(set(finding["evidence_ids"]).issubset(check_names))
            self.assertTrue(finding["message"])
            self.assertTrue(finding["next_step"])


if __name__ == "__main__":
    unittest.main()
