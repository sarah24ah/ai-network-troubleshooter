"""Exercise real loopback sockets and controlled resolver failures."""

from contextlib import contextmanager
import json
from pathlib import Path
import socket
import ssl
import subprocess
from threading import Thread
import time
import unittest
from unittest.mock import patch

from diagnostics.dns_check import check_dns
from diagnostics.http_check import check_http
from diagnostics.target import parse_target
from diagnostics.tcp_check import check_tcp
from diagnostics.tls_check import check_tls
from lab.server import LabHandler, LabServer
from tests.support import local_http_server, url_for


ADDRESS = {"ip": "127.0.0.1", "family": "IPv4"}
FIXTURES = Path(__file__).parent / "fixtures"


@contextmanager
def local_tls_server():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(FIXTURES / "localhost-cert.pem", FIXTURES / "localhost-key.pem")
    sni_names = []
    context.set_servername_callback(lambda connection, name, ssl_context: sni_names.append(name))
    server = LabServer(("127.0.0.1", 0), LabHandler)
    server.sni_names = sni_names
    server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class DnsTests(unittest.TestCase):
    def test_ip_literal_does_not_launch_resolver(self):
        with patch("diagnostics.dns_check.subprocess.run") as worker:
            result = check_dns(parse_target("http://127.0.0.1/"), 1)
        worker.assert_not_called()
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.evidence["addresses"], [ADDRESS])

    def test_resolver_failure_is_recorded(self):
        output = json.dumps({"addresses": [], "error": "name_not_found", "resolver_error_code": -2})
        completed = subprocess.CompletedProcess([], 0, output, "")
        with patch("diagnostics.dns_check.subprocess.run", return_value=completed):
            result = check_dns(parse_target("https://missing.test"), 1)
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.error, "name_not_found")
        self.assertEqual(result.evidence["addresses"], [])

    def test_resolver_timeout_is_recorded(self):
        with patch("diagnostics.dns_check.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 1)):
            result = check_dns(parse_target("https://missing.test"), 1)
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.error, "timeout")

    def test_worker_failure_is_distinct_from_missing_hostname(self):
        with patch("diagnostics.dns_check.subprocess.run", return_value=subprocess.CompletedProcess([], 1, "", "")):
            result = check_dns(parse_target("https://example.test"), 1)
        self.assertEqual(result.error, "resolver_worker_error")


class TcpTests(unittest.TestCase):
    def test_open_port_reports_actual_selected_address(self):
        with local_http_server() as server:
            result = check_tcp(parse_target(url_for(server)), [ADDRESS], 1)
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.evidence["selected_address"], ADDRESS)

    def test_non_listening_port_reports_refusal(self):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
            result = check_tcp(parse_target(f"http://127.0.0.1:{port}/"), [ADDRESS], 1)
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.error, "refused")

    def test_connection_timeout_is_not_labeled_firewall(self):
        with patch("diagnostics.tcp_check.open_connection", side_effect=TimeoutError):
            result = check_tcp(parse_target("http://127.0.0.1/"), [ADDRESS], 1)
        self.assertEqual(result.error, "timeout")
        self.assertNotIn("firewall", result.summary.lower())


class HttpTests(unittest.TestCase):
    def test_received_http_errors_are_still_responses(self):
        with local_http_server() as server:
            for path, status in [("/", 200), ("/missing", 404), ("/error", 503)]:
                with self.subTest(path=path):
                    result = check_http(parse_target(url_for(server, path)), ADDRESS, 1)
                    self.assertEqual(result.status, "pass")
                    self.assertEqual(result.evidence["status_code"], status)
                    self.assertFalse(result.evidence["response_body_read"])

    def test_redirect_is_not_followed(self):
        requests = []

        class RecordingHandler(LabHandler):
            def do_GET(self):
                requests.append(self.path)
                super().do_GET()

        with local_http_server(RecordingHandler) as server:
            result = check_http(parse_target(url_for(server, "/redirect")), ADDRESS, 1)
        self.assertEqual(result.evidence["status_code"], 302)
        self.assertFalse(result.evidence["redirects_followed"])
        self.assertEqual(requests, ["/redirect"])

    def test_original_hostname_and_path_are_sent_to_selected_ip(self):
        requests = []

        class RecordingHandler(LabHandler):
            def do_GET(self):
                requests.append((self.headers.get("Host"), self.path))
                super().do_GET()

        with local_http_server(RecordingHandler) as server:
            target = parse_target(f"http://vhost.test:{server.server_port}/?token=private-value")
            result = check_http(target, ADDRESS, 1)
            expected_host = f"vhost.test:{server.server_port}"
        self.assertEqual(result.status, "pass")
        self.assertEqual(requests, [(expected_host, "/?token=private-value")])
        self.assertNotIn("private-value", json.dumps(result.evidence))

    def test_slow_response_times_out_without_waiting_for_body(self):
        with local_http_server(slow_delay=0.6) as server:
            started = time.monotonic()
            result = check_http(parse_target(url_for(server, "/slow")), ADDRESS, 0.1)
            duration = time.monotonic() - started
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.error, "timeout")
        self.assertLess(duration, 0.5)


class TlsTests(unittest.TestCase):
    def test_untrusted_local_certificate_is_rejected(self):
        with local_tls_server() as server:
            target = parse_target(f"https://localhost:{server.server_port}/")
            result = check_tls(target, ADDRESS, 2)
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.error, "certificate_verification_failed")

    def test_explicitly_trusted_test_certificate_passes(self):
        trusted = ssl.create_default_context(cafile=str(FIXTURES / "localhost-cert.pem"))
        with local_tls_server() as server:
            target = parse_target(f"https://localhost:{server.server_port}/")
            with patch("diagnostics.tls_check.ssl.create_default_context", return_value=trusted):
                result = check_tls(target, ADDRESS, 2)
            self.assertEqual(server.sni_names, ["localhost"])
        self.assertEqual(result.status, "pass")
        self.assertTrue(result.evidence["certificate_verified"])

    def test_https_headers_arrive_with_trusted_test_certificate(self):
        trusted = ssl.create_default_context(cafile=str(FIXTURES / "localhost-cert.pem"))
        with local_tls_server() as server:
            target = parse_target(f"https://localhost:{server.server_port}/")
            with patch("diagnostics.http_check.ssl.create_default_context", return_value=trusted):
                result = check_http(target, ADDRESS, 2)
            self.assertEqual(server.sni_names, ["localhost"])
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.evidence["status_code"], 200)

    def test_trusted_certificate_with_wrong_hostname_is_rejected(self):
        trusted = ssl.create_default_context(cafile=str(FIXTURES / "localhost-cert.pem"))
        with local_tls_server() as server:
            target = parse_target(f"https://wrong.test:{server.server_port}/")
            with patch("diagnostics.tls_check.ssl.create_default_context", return_value=trusted):
                result = check_tls(target, ADDRESS, 2)
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.error, "certificate_verification_failed")

    def test_http_stage_also_verifies_its_new_tls_connection(self):
        with local_tls_server() as server:
            target = parse_target(f"https://localhost:{server.server_port}/")
            result = check_http(target, ADDRESS, 2)
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.error, "certificate_verification_failed")
        self.assertEqual(result.evidence["failure_phase"], "tls_handshake")


if __name__ == "__main__":
    unittest.main()
