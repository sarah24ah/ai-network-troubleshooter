"""No external DNS, public TCP connection or API account required."""

from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from cloud_policy import PROJECT_HOST, PROJECT_URL, BlockedTarget, RunBudget, approved_target, hostname, require_public
from diagnostics.models import CheckResult
from diagnostics.runner import run_diagnostics
from lab.server import LabHandler, LabServer

HOST = "dashboard.example.test"
ORIGIN = "https://" + HOST
PUBLIC = {"ip": "93.184.216.34", "family": "IPv4"}
OTHER = {"ip": "2606:4700:4700::1111", "family": "IPv6"}


class PolicyTests(unittest.TestCase):
    def test_project_url_is_pinned_and_requires_approval(self):
        with self.assertRaises(BlockedTarget):
            approved_target(PROJECT_HOST, (HOST,))
        self.assertEqual(approved_target(PROJECT_HOST, (PROJECT_HOST,)),
                         "https://sarah24ah.github.io/ai-network-troubleshooter/")
        for suffix in ("/other", "/?q=abc", "/../", ":8080", "/#anything"):
            with self.assertRaises(ValueError):
                approved_target(PROJECT_HOST + suffix, (PROJECT_HOST,))

    def test_approved_origin_is_reconstructed(self):
        for raw in (HOST, HOST.upper(), ORIGIN, ORIGIN + "/", ORIGIN + ":443/"):
            self.assertEqual(approved_target(raw, (HOST,)), ORIGIN + "/")

    def test_exact_hosts_only(self):
        for raw in ("*.example.test", "127.0.0.1", "localhost", "site.local", HOST + "/",
                    "https://" + HOST, "::1", "a..example"):
            with self.subTest(value=raw), self.assertRaises(ValueError):
                hostname(raw)

    def test_unapproved_names_and_non_root_urls_never_resolve(self):
        cases = ("", None, [], "127.0.0.1", "[::1]", "localhost", "other.example.test",
                 "sub." + HOST, HOST + ".other.test", ORIGIN + "/login", ORIGIN + "?token=1",
                 ORIGIN + "#section", "http://" + HOST, HOST + ":8000", "user@" + HOST)
        for value in cases:
            with self.subTest(value=value), self.assertRaises(ValueError):
                approved_target(value, (HOST,))

    def test_address_policy_allows_global_unicast(self):
        require_public([PUBLIC, OTHER])

    def test_special_and_private_ranges_are_blocked(self):
        cases = ["0.0.0.0", "127.0.0.1", "10.1.2.3", "172.16.1.1", "192.168.1.1",
                 "100.64.1.1", "169.254.169.254", "168.63.129.16", "192.0.2.1", "224.0.0.1",
                 "::", "::1", "::ffff:127.0.0.1", "fe80::1", "fc00::123", "ff02::1",
                 "64:ff9b::1", "2002::1", "2001:db8::1", "not_an_address", None]
        for ip in cases:
            with self.subTest(ip=ip), self.assertRaises(BlockedTarget):
                require_public([PUBLIC, {"ip": ip}])
        with self.assertRaises(BlockedTarget):
            require_public([])

    def test_mixed_result_stops_before_any_connection(self):
        dns = CheckResult("dns", "pass", 1, "fixture", {"addresses": [PUBLIC, {"ip": "::1"}]})
        with patch("diagnostics.runner.check_dns", return_value=dns), \
                patch("diagnostics.runner.check_tcp") as tcp, self.assertRaises(BlockedTarget):
            run_diagnostics(HOST, address_policy=require_public)
        tcp.assert_not_called()

    def test_budget_recovers_and_limits_all_hosts(self):
        budget = RunBudget(interval=60, total=3, per_target=2)
        with patch("cloud_policy.time.monotonic", return_value=1):
            self.assertTrue(budget.reserve("one"))
            self.assertTrue(budget.reserve("one"))
            self.assertFalse(budget.reserve("one"))
            self.assertTrue(budget.reserve("two"))
            self.assertFalse(budget.reserve("three"))
        with patch("cloud_policy.time.monotonic", return_value=61):
            self.assertTrue(budget.reserve("one"))


@unittest.skipUnless(importlib.util.find_spec("flask"), "Optional cloud dependencies required")
class CloudAPITests(unittest.TestCase):
    def setUp(self):
        from cloud_app import create_app
        self.create = create_app
        self.env = {"RENDER_EXTERNAL_HOSTNAME": HOST, "APPROVED_HOSTS": "docs.example.test",
                    "PUBLIC_ORIGIN": ""}
        with patch.dict(os.environ, self.env):
            self.app = create_app()
        self.client = self.app.test_client()
        self.config = self.client.get("/api/config", base_url=ORIGIN).get_json()
        self.headers = {"X-Dashboard-Token": self.config["token"], "Origin": ORIGIN}

    def post(self, target=HOST, timeout=5, client=None, headers=None):
        return (client or self.client).post(
            "/api/run", base_url=ORIGIN, json={"target": target, "timeout": timeout},
            headers=self.headers if headers is None else headers,
        )

    def test_cloud_startup_and_static_asset_boundaries(self):
        self.assertEqual(self.config["mode"], "cloud")
        self.assertEqual(self.config["hosts"], [HOST, "docs.example.test"])
        self.assertNotIn("lab", self.config)
        self.assertEqual(len(self.config["demos"]), 6)
        self.assertTrue(all(d["source"] == "demo" for d in self.config["demos"]))
        self.assertEqual(self.client.get("/healthz").get_json(), {"status": "ok"})
        for path in ["/", "/style.css", "/mark.svg", "/app.js", "/signal-v1.mp4",
                     "/signal-poster.webp", "/http-code.png"]:
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)
                self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
                self.assertEqual(response.headers["Cache-Control"], "no-store")
        for path in ["/.env", "/dashboard.py", "/lab/server.py", "/tests/fixtures/localhost-key.pem"]:
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_dashboard_media_and_byte_ranges(self):
        for path, mime in [("/signal-v1.mp4", "video/mp4"), ("/signal-poster.webp", "image/webp"),
                           ("/http-code.png", "image/png")]:
            with self.client.get(path) as r:
                self.assertEqual(r.mimetype, mime)
                self.assertTrue(r.data)
        with self.client.get("/signal-v1.mp4", headers={"Range": "bytes=0-31"}) as r:
            self.assertEqual(r.status_code, 206)
            self.assertEqual(len(r.data), 32)
            self.assertIn(b"ftyp", r.data)
        self.assertEqual(self.client.get("/another.mp4").status_code, 404)

    def test_no_configuration_means_no_live_targets(self):
        with patch.dict(os.environ, {k: "" for k in self.env}):
            client = self.create().test_client()
        self.assertEqual(client.get("/api/config").get_json()["hosts"], [])

    def test_project_page_destination_and_same_origin_api(self):
        with patch.dict(os.environ, {**self.env, "APPROVED_HOSTS": PROJECT_HOST}):
            client = self.create().test_client()
        config = client.get("/api/config", base_url=ORIGIN).get_json()
        self.assertEqual(config["urls"], {HOST: ORIGIN + "/", PROJECT_HOST: PROJECT_URL})
        headers = {"X-Dashboard-Token": config["token"], "Origin": ORIGIN}
        with patch("cloud_app.run_diagnostics", side_effect=BlockedTarget("fixture")) as runner:
            preflight = client.options("/api/run", base_url=ORIGIN, headers={"Origin": "https://" + PROJECT_HOST})
            self.assertNotIn("Access-Control-Allow-Origin", preflight.headers)
            self.assertEqual(self.post(PROJECT_HOST, client=client, headers={
                **headers, "Origin": "https://" + PROJECT_HOST}).status_code, 403)
            response = client.post("/api/run?x=1", base_url=ORIGIN, headers=headers,
                                   json={"target": PROJECT_HOST, "timeout": 5})
            self.assertEqual(response.status_code, 400)
            runner.assert_not_called()
            self.post(PROJECT_HOST, client=client, headers=headers)
            runner.assert_called_once_with(PROJECT_URL, 5, address_policy=require_public)

    def test_invalid_target_does_not_start_runner(self):
        with patch("cloud_app.run_diagnostics") as runner:
            for value in ("other.example.test", "127.0.0.1", HOST + "/data", HOST + ":80", None):
                self.assertIn(self.post(value).status_code, (400, 403))
            for seconds in [0, -1, 0.5, 30, True, None, "5", [], float("nan")]:
                self.assertEqual(self.post(timeout=seconds).status_code, 400)
            runner.assert_not_called()

    def test_origin_token_and_request_limits(self):
        with patch("cloud_app.run_diagnostics") as runner:
            for updates in [{"Origin": "https://other.test"}, {"Origin": "null"},
                            {"X-Dashboard-Token": ""}, {"Host": "other.test"}]:
                self.assertEqual(self.post(headers={**self.headers, **updates}).status_code, 403)
            self.assertEqual(self.post(headers={}).status_code, 403)
            for data, content_type, status in [
                ("{", "application/json", 400), ("{}", "application/json", 400),
                (" " * 3000, "application/json", 413), ("{}", "text/plain", 415),
            ]:
                response = self.client.post("/api/run", base_url=ORIGIN, data=data,
                                            content_type=content_type, headers=self.headers)
                self.assertEqual(response.status_code, status)
            runner.assert_not_called()

    def test_mixed_dns_results_do_not_leak(self):
        dns = CheckResult("dns", "pass", 1, "test", {"addresses": [PUBLIC, {"ip": "10.1.1.1"}]})
        with patch("diagnostics.runner.check_dns", return_value=dns), \
                patch("diagnostics.runner.check_tcp") as tcp:
            result = self.post()
        self.assertEqual(result.status_code, 403)
        self.assertNotIn("10.1.1.1", result.get_data(as_text=True))
        tcp.assert_not_called()

    def test_stages_reuse_validated_address(self):
        dns = CheckResult("dns", "pass", 2, "test", {"addresses": [PUBLIC, OTHER]})
        tcp = CheckResult("tcp", "pass", 2, "test", {"selected_address": PUBLIC, "port": 443})
        tls = CheckResult("tls", "pass", 3, "test", {"certificate_verified": True})
        http = CheckResult("http", "pass", 4, "test", {"status_code": 503})
        with patch("diagnostics.runner.check_dns", return_value=dns) as resolve, \
                patch("diagnostics.runner.check_tcp", return_value=tcp) as connect, \
                patch("diagnostics.runner.check_tls", return_value=tls) as secure, \
                patch("diagnostics.runner.check_http", return_value=http) as headers:
            response = self.post()
        self.assertEqual(response.status_code, 200)
        report = response.get_json()
        self.assertEqual(report["source"], "cloud")
        self.assertEqual(report["outcome"], "attention")
        self.assertEqual(report["checks"][-1]["status"], "pass")
        self.assertEqual(report["collector"]["location"], "cloud server")
        self.assertNotIn("python", report["collector"])
        resolve.assert_called_once()
        self.assertEqual(connect.call_args.args[1], [PUBLIC, OTHER])
        self.assertEqual(secure.call_args.args[1], PUBLIC)
        self.assertEqual(headers.call_args.args[1], PUBLIC)

    def test_rate_limit_resists_forged_forwarding_headers(self):
        failure = CheckResult("dns", "fail", 1, "test", {}, "resolution_error")
        with patch("diagnostics.runner.check_dns", return_value=failure) as dns:
            for i in range(6):
                response = self.post(headers={**self.headers, "X-Forwarded-For": f"192.0.2.{i}"})
                self.assertEqual(response.status_code, 200)
            self.assertEqual(self.post().status_code, 429)
            self.assertEqual(dns.call_count, 6)

    def test_concurrency_and_recovery(self):
        barrier = threading.Barrier(3, timeout=5)
        release = threading.Event()

        def held(*args, **kwargs):
            barrier.wait()
            release.wait(timeout=5)
            raise BlockedTarget("Test fixture.")

        with ThreadPoolExecutor(max_workers=2) as pool, patch("cloud_app.run_diagnostics", side_effect=held):
            jobs = [pool.submit(self.post, client=self.app.test_client()) for _ in range(2)]
            try:
                barrier.wait()
                self.assertEqual(self.post().status_code, 429)
            finally:
                release.set()
            self.assertTrue(all(j.result().status_code == 403 for j in jobs))
        failure = CheckResult("dns", "fail", 1, "test", {}, "resolution_error")
        with patch("diagnostics.runner.check_dns", return_value=failure):
            self.assertEqual(self.post().status_code, 200)

    def test_internal_error_stays_private(self):
        with patch("cloud_app.run_diagnostics", side_effect=RuntimeError("internal detail")), \
                self.assertLogs(self.app.logger, level="ERROR"):
            result = self.post()
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("internal detail", result.get_data(as_text=True))
        self.assertNotIn("checks", result.get_json())


    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL command needed for an ephemeral lab certificate")
    def test_cloud_api_to_isolated_https_lab(self):
        # Only DNS and socket routing are substituted. Keep certificate and hostname
        # checks active against a short-lived test trust anchor in a private directory.
        with TemporaryDirectory() as tmp:
            cert, key = Path(tmp) / "cert.pem", Path(tmp) / "key.pem"
            subprocess.run([
                "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-subj", "/CN=" + HOST, "-addext", "subjectAltName=DNS:" + HOST,
                "-days", "1", "-keyout", str(key), "-out", str(cert),
            ], check=True, timeout=20, capture_output=True)
            trust = ssl.create_default_context(cafile=str(cert))
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            with LabServer(("127.0.0.1", 0), LabHandler) as server:
                server.socket = context.wrap_socket(server.socket, server_side=True)
                thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
                thread.start()
                try:
                    def lab_connection(address, port, deadline):
                        self.assertEqual(address, PUBLIC)
                        self.assertEqual(port, 443)
                        return socket.create_connection(server.server_address, deadline.remaining())

                    dns = CheckResult("dns", "pass", 1, "Controlled address", {"addresses": [PUBLIC]})
                    with patch("diagnostics.runner.check_dns", return_value=dns), \
                            patch("diagnostics.tcp_check.open_connection", lab_connection), \
                            patch("diagnostics.tls_check.open_connection", lab_connection), \
                            patch("diagnostics.http_check.open_connection", lab_connection), \
                            patch("ssl.create_default_context", return_value=trust):
                        report = self.post().get_json()
                finally:
                    server.shutdown()
                    thread.join(timeout=2)
        self.assertEqual(report["source"], "cloud")
        self.assertEqual(report["outcome"], "ok")
        self.assertTrue(report["checks"][2]["evidence"]["certificate_verified"])
        self.assertEqual(report["checks"][3]["evidence"]["status_code"], 200)


if __name__ == "__main__":
    unittest.main()
