"""End-to-end HTTP tests for the dashboard using only loopback fixtures."""

import http.client
import json
import socket
import threading
import unittest
from unittest.mock import patch

from dashboard import ASSETS, dashboard
from diagnostics.models import CheckResult
from lab.samples import demo_reports
from tests.test_probes import local_tls_server


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = cls.enterClassContext(dashboard())
        thread = threading.Thread(target=cls.app.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 2)
        cls.addClassCleanup(cls.app.shutdown)

    def request(self, method="GET", path="/", body=None, headers=None):
        with self.subTest(method=method, path=path):
            self.assertEqual(self.app.server_address[0], "127.0.0.1")
        client = http.client.HTTPConnection(*self.app.server_address, timeout=12)
        try:
            client.request(method, path, body=body, headers=headers or {})
            response = client.getresponse()
            return response.status, response.headers, response.read()
        finally:
            client.close()

    def post(self, body, **overrides):
        headers = {
            "Origin": self.app.origin,
            "Content-Type": "application/json",
            "X-Dashboard-Token": self.app.token,
            **overrides,
        }
        status, _, raw = self.request("POST", "/api/run", body, headers)
        return status, json.loads(raw)

    def run_target(self, target, timeout=5):
        status, report = self.post(json.dumps({"target": target, "timeout": timeout}))
        self.assertEqual(status, 200, report)
        return report

    def test_assets_and_privacy_headers(self):
        for path in ASSETS:
            with self.subTest(path=path):
                status, headers, body = self.request(path=path)
                self.assertEqual(status, 200)
                self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertGreater(len(body), 0)
        self.assertEqual(self.request(path="/reports/")[0], 404)
        self.assertEqual(self.request(path="/main.py")[0], 404)
        self.assertEqual(self.request(path="/api/run")[0], 404)

    def test_startup_has_no_target_traffic(self):
        with patch("dashboard.run_diagnostics") as runner:
            status, _, raw = self.request(path="/api/config")
            self.assertEqual(status, 200)
            config = json.loads(raw)
            self.assertEqual(config["lab"], self.app.lab_url)
            self.assertEqual(config["token"], self.app.token)
            self.assertEqual(config["demos"], demo_reports())
            runner.assert_not_called()

    def test_demo_is_distinct_and_no_lookup_is_needed(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError("Unexpected DNS")), \
                patch("socket.socket", side_effect=AssertionError("Unexpected socket")):
            examples = demo_reports()
        self.assertEqual(len(examples), 6)
        for report in examples:
            self.assertEqual(report["source"], "demo")
            self.assertIsNone(report["started_at"])
            self.assertTrue(report["target"]["host"].endswith(".test"))
            self.assertTrue(report["findings"][0]["next_step"])
            self.assertEqual([c["name"] for c in report["checks"]], ["dns", "tcp", "tls", "http"])
        self.assertEqual(examples[2]["checks"][-1]["status"], "skipped")

    def test_local_cases_report_real_responses(self):
        for path, code, outcome in [
            ("/", 200, "ok"), ("/missing", 404, "attention"),
            ("/error", 503, "attention"), ("/redirect", 302, "ok"),
        ]:
            with self.subTest(case=path):
                report = self.run_target(self.app.lab_url + path)
                self.assertEqual(report["source"], "local_lab")
                self.assertTrue(report["started_at"])
                self.assertEqual(report["outcome"], outcome)
                dns, tcp, tls, http = report["checks"]
                self.assertEqual(dns["evidence"]["source"], "ip_literal")
                self.assertEqual(tcp["status"], "pass")
                self.assertEqual(tls["status"], "skipped")
                self.assertEqual(http["status"], "pass")
                self.assertEqual(http["evidence"]["status_code"], code)
                self.assertFalse(http["evidence"]["redirects_followed"])

    def test_delayed_headers_timeout_then_recovery(self):
        url = self.app.lab_url + "/slow"
        report = self.run_target(url, 0.5)
        self.assertEqual(report["findings"][0]["code"], "http_timeout")
        self.assertEqual(self.run_target(url)["checks"][-1]["evidence"]["status_code"], 200)

    def test_real_local_hostname_resolution(self):
        url = self.app.lab_url.replace("127.0.0.1", "localhost")
        report = self.run_target(url)
        self.assertEqual(report["source"], "local_lab")
        self.assertEqual(report["checks"][0]["evidence"]["source"], "system_resolver")
        self.assertEqual(report["checks"][-1]["evidence"]["status_code"], 200)

    def test_live_untrusted_tls_stops_before_http(self):
        with local_tls_server() as server:
            report = self.run_target(f"127.0.0.1:{server.server_port}")
        self.assertEqual(report["source"], "live")
        self.assertEqual(report["target"]["scheme"], "https")
        self.assertEqual(report["checks"][2]["error"], "certificate_verification_failed")
        self.assertEqual(report["checks"][3]["status"], "skipped")

    def test_refusal_is_live_not_demo(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            report = self.run_target(f"http://127.0.0.1:{sock.getsockname()[1]}/")
        self.assertEqual(report["source"], "live")
        self.assertEqual(report["findings"][0]["code"], "tcp_refused")
        self.assertEqual(report["checks"][-1]["status"], "skipped")

    def test_controlled_dns_failure_preserves_evidence(self):
        failed = CheckResult("dns", "fail", 5, "Test lookup failed.", {}, "name_not_found")
        with patch("diagnostics.runner.check_dns", return_value=failed):
            report = self.run_target("missing.test")
        self.assertEqual(report["target"]["url"], "https://missing.test/")
        self.assertEqual(report["findings"][0]["code"], "dns_resolution_failed")
        self.assertTrue(all(c["status"] == "skipped" for c in report["checks"][1:]))

    def test_export_does_not_contain_query_or_fragment(self):
        report = self.run_target(self.app.lab_url + "/?key=secret-value#private-marker")
        self.assertTrue(report["target"]["query_redacted"])
        self.assertNotIn("secret-value", json.dumps(report))
        self.assertNotIn("private-marker", json.dumps(report))
        self.assertNotIn(self.app.token, json.dumps(report))

    def test_reject_invalid_targets_and_timeouts(self):
        with patch("diagnostics.runner.check_dns") as dns:
            for target in ["", " ", [], None, "two hosts", "ftp://host", "https://u:p@host/",
                           "https://host:0", "q" * 4097]:
                with self.subTest(target=str(target)[:25]):
                    status, data = self.post(json.dumps({"target": target, "timeout": 1}))
                    self.assertEqual(status, 400)
                    self.assertTrue(data["error"])
            for timeout in [0, -1, True, None, "1", [], 31, float("nan"), float("inf"), 10**500]:
                status, _ = self.post(json.dumps({"target": "localhost", "timeout": timeout}))
                self.assertEqual(status, 400)
            dns.assert_not_called()

    def test_local_access_controls(self):
        data = json.dumps({"target": "localhost", "timeout": 1})
        with patch("dashboard.run_diagnostics") as runner:
            self.assertEqual(self.request(path="/api/config", headers={"Host": "other.test"})[0], 403)
            for headers in [{"Origin": "https://other.test"}, {"Origin": "null"},
                            {"Host": "unknown.test"}, {"X-Dashboard-Token": "wrong"}]:
                self.assertEqual(self.post(data, **headers)[0], 403)
            self.assertEqual(self.request("POST", "/api/run", data)[0], 403)
            self.assertEqual(self.post(data, **{"Content-Type": "text/plain"})[0], 415)
            runner.assert_not_called()

    def test_malformed_and_oversized_requests(self):
        for value in [b"{", b"\xff", b"[]", b"{}", b'{"target":"localhost"}', b" " * 33_000]:
            self.assertEqual(self.post(value)[0], 400)

    def test_busy_does_not_start_another_run(self):
        data = json.dumps({"target": self.app.lab_url, "timeout": 1})
        with self.app.busy, patch("dashboard.run_diagnostics") as runner:
            self.assertEqual(self.post(data)[0], 409)
            runner.assert_not_called()

    def test_unexpected_error_releases_lock_and_returns_no_sample(self):
        with patch("dashboard.run_diagnostics", side_effect=RuntimeError("private detail")):
            status, body = self.post(json.dumps({"target": self.app.lab_url, "timeout": 1}))
            self.assertEqual(status, 500)
            self.assertEqual(list(body), ["error"])
            self.assertNotIn("private detail", body["error"])
        self.assertEqual(self.run_target(self.app.lab_url)["outcome"], "ok")
