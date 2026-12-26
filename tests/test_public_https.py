"""Public website checks with controlled DNS and an isolated TLS server."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import importlib.util
import json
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

from cloud_policy import BlockedTarget, PROJECT_HOST, PROJECT_URL, RunBudget, client_key, cloud_target
from diagnostics._network import Deadline
from public_https import _query, check_website

HOST = "www.example.com"
ORIGIN = "https://dashboard.example.com"
IP = "93.184.216.34"


def answer(kind=1, data=IP):
    return {"Status": 0, "TC": False, "Answer": [{"type": kind, "data": data}]}


EMPTY = {"Status": 0, "TC": False}


def dns_replies(replies):
    """Return each family by name, independent of worker scheduling."""
    def lookup(host, kind, deadline):
        index = 0 if kind == "A" else 1
        reply = replies[index] if index < len(replies) else EMPTY
        if isinstance(reply, Exception):
            raise reply
        return reply
    return lookup


class PublicPolicyTests(unittest.TestCase):
    def test_scope_depends_on_exact_operator_list(self):
        self.assertEqual(cloud_target("HTTPS://WWW.Example.com:443/", (), True),
                         ("https://www.example.com/", True))
        self.assertEqual(cloud_target(PROJECT_HOST, (PROJECT_HOST,), True), (PROJECT_URL, False))
        self.assertTrue(cloud_target("other." + PROJECT_HOST, (PROJECT_HOST,), True)[1])
        self.assertEqual(cloud_target(PROJECT_HOST, (), True), ("https://" + PROJECT_HOST + "/", True))
        with self.assertRaises(BlockedTarget):
            cloud_target(HOST, (PROJECT_HOST,), False)

    def test_only_public_website_names(self):
        for raw in (None, 2, [], "", "a" * 64 + ".com", "site..org", "site.com.", "not a.site",
                    "127.0.0.1", "[::1]", "localhost", "internal", "app.internal", "app.local",
                    "router.lan", "a.home.arpa", "site.onion", "ftp://site.com", "http://site.com",
                    HOST + ":8443", HOST + "/file", HOST + "//", "https://user@" + HOST,
                    HOST + "/../", HOST + "?", HOST + "#", HOST + "\r\n", "x%2ey.org", "sïte.com",
                    "site.com\\foo", "site.com:443:443", "foo.com,bar.com"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                cloud_target(raw, (), True)

    def test_proxy_and_visitor_limits(self):
        self.assertEqual(client_key("peer", "1.1.1.1", False), "peer")
        self.assertEqual(client_key("peer", "1.1.1.1, 8.8.8.8, 10.0.0.1", True), "8.8.8.8")
        self.assertEqual(client_key("peer", "not an address", True), "peer")
        budget = RunBudget(per_client=1)
        self.assertTrue(budget.reserve("one", "visitor"))
        self.assertFalse(budget.reserve("two", "visitor"))
        self.assertTrue(budget.reserve("two", "another"))

    def test_resolver_endpoint_and_response_size(self):
        with patch("public_https.http.HTTPSConnection") as create:
            conn = create.return_value
            response = conn.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = json.dumps(answer()).encode()
            self.assertEqual(_query(HOST, "A", Deadline(2)), answer())
            self.assertEqual(create.call_args.args, ("dns.google",))
            self.assertEqual(conn.request.call_args.args, (
                "GET", "/resolve?name=www.example.com&type=A&edns_client_subnet=0.0.0.0/0"))
            response.read.return_value = b" " * 65537
            with self.assertRaises(ValueError):
                _query(HOST, "A", Deadline(2))
            response.status = 302
            with self.assertRaises(ValueError):
                _query(HOST, "A", Deadline(2))

    def test_mixed_addresses_stop_all_connections(self):
        for replies in ([answer(), answer(28, "fc00::1")], [answer(1, "169.254.169.254"), EMPTY],
                        [answer(1, "127.0.0.1"), answer(28, "2606:4700:4700::1111")]):
            with self.subTest(replies=replies), patch("public_https._query", side_effect=dns_replies(replies)), \
                    patch("public_https.open_connection") as connect:
                with self.assertRaises(BlockedTarget):
                    check_website(HOST, 2, RunBudget())
                connect.assert_not_called()

    def test_failed_or_incomplete_resolution_stops_before_connect(self):
        for replies in ([answer(), {**EMPTY, "TC": True}], [answer(), {"Status": 2}],
                        [answer(), answer(1, IP)], [answer(), TimeoutError()],
                        [EMPTY, EMPTY], [answer(), answer(28, "malformed")], [None]):
            with self.subTest(replies=replies), patch("public_https._query", side_effect=dns_replies(replies)), \
                    patch("public_https.open_connection") as connect:
                report = check_website(HOST, 2, RunBudget())
                connect.assert_not_called()
                self.assertEqual([c["status"] for c in report["checks"]], ["fail"] + ["skipped"] * 3)
                self.assertNotIn(IP, json.dumps(report))

    def test_timeout_stops_dependent_checks(self):
        with patch("public_https._query", side_effect=dns_replies([answer(), EMPTY])), \
                patch("public_https.open_connection", side_effect=TimeoutError("sensitive detail")), \
                patch("public_https._head") as head:
            report = check_website(HOST, 2, RunBudget())
            self.assertEqual(report["findings"][0]["code"], "tcp_timeout")
            self.assertNotIn("sensitive detail", json.dumps(report))
            head.assert_not_called()


@unittest.skipUnless(importlib.util.find_spec("flask"), "Cloud dependencies required")
class PublicAPITests(unittest.TestCase):
    def setUp(self):
        from cloud_app import create_app
        with patch.dict(os.environ, {"PUBLIC_HTTPS_CHECKS": "on", "APPROVED_HOSTS": PROJECT_HOST,
                                     "PUBLIC_ORIGIN": ORIGIN, "RENDER_EXTERNAL_HOSTNAME": ""}):
            self.client = create_app().test_client()
        config = self.client.get("/api/config", base_url=ORIGIN).get_json()
        self.assertTrue(config["publicHttps"])
        self.headers = {"Origin": ORIGIN, "X-Dashboard-Token": config["token"]}

    def post(self, target, **extra):
        return self.client.post("/api/run", base_url=ORIGIN, headers=self.headers,
                                json={"target": target, "timeout": 2, **extra})

    def test_authentication_and_input_checks_precede_lookups(self):
        with patch("public_https._query") as query, patch("cloud_app.run_diagnostics") as runner:
            self.assertEqual(self.post(HOST, scope="approved").status_code, 400)
            self.assertEqual(self.post(HOST + "/files").status_code, 400)
            self.assertEqual(self.post("localhost").status_code, 400)
            self.headers.pop("X-Dashboard-Token")
            self.assertEqual(self.post(HOST).status_code, 403)
            query.assert_not_called()
            runner.assert_not_called()

    def test_approved_routing_survives_public_mode(self):
        with patch("cloud_app.run_diagnostics", return_value={"limitations": [""]}) as runner, \
                patch("cloud_app.check_website") as public:
            self.assertEqual(self.post(PROJECT_HOST).status_code, 200)
            self.assertEqual(runner.call_args.args, (PROJECT_URL, 2))
            public.assert_not_called()

    def test_restricted_answer_does_not_leak(self):
        with patch("public_https._query", side_effect=dns_replies([answer(), answer(28, "::1")])), \
                patch("public_https.open_connection") as connect:
            result = self.post(HOST)
            self.assertEqual(result.status_code, 403)
            self.assertNotIn("::1", result.get_data(as_text=True))
            connect.assert_not_called()

    def test_aliases_share_one_destination_limit(self):
        with patch("public_https._query", side_effect=dns_replies([answer(), EMPTY])), \
                patch("public_https.open_connection", side_effect=TimeoutError()) as connect:
            for i in range(3):
                self.assertEqual(self.post(f"h{i}." + HOST).status_code, 200)
            response = self.post("alias." + HOST)
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.headers.get("Retry-After"), "60")
            self.assertEqual(connect.call_count, 3)

    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL required for an ephemeral test certificate")
    def test_verified_head_only_and_mismatched_certificate(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_HEAD(self):
                requests.append((self.command, self.path, self.headers))
                self.send_response(302)
                self.send_header("Location", "https://localhost/private")
                self.send_header("Set-Cookie", "secret-value")
                self.end_headers()

        with TemporaryDirectory() as temp:
            cert, key = Path(temp) / "cert.pem", Path(temp) / "key.pem"
            subprocess.run([
                "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                "-subj", "/CN=" + HOST, "-addext", "subjectAltName=DNS:" + HOST,
                "-keyout", str(key), "-out", str(cert),
            ], check=True, capture_output=True, timeout=20)
            trust = ssl.create_default_context(cafile=str(cert))
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            with HTTPServer(("127.0.0.1", 0), Handler) as server:
                server.socket = context.wrap_socket(server.socket, server_side=True)
                thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
                thread.start()

                def connect(address, port, deadline):
                    self.assertEqual((address, port), ({"ip": IP}, 443))
                    return socket.create_connection(server.server_address, deadline.remaining())

                try:
                    with patch("public_https._query", side_effect=dns_replies([answer(), EMPTY])) as query, \
                            patch("public_https.open_connection", side_effect=connect) as route, \
                            patch("ssl.create_default_context", return_value=trust):
                        report = self.post(HOST).get_json()
                        bad = self.post("different.example.com").get_json()
                finally:
                    server.shutdown()
                    thread.join(timeout=2)
        self.assertEqual(query.call_count, 4)
        for i in (0, 2):
            self.assertCountEqual([c.args[1] for c in query.call_args_list[i:i+2]], ["A", "AAAA"])
        self.assertEqual(report["checks"][0]["evidence"]["ipv4_count"], 1)
        self.assertEqual(report["checks"][0]["evidence"]["ipv6_count"], 0)
        self.assertTrue(report["checks"][2]["evidence"]["certificate_not_after"])
        self.assertEqual(route.call_count, 2)
        self.assertEqual(len(requests), 1)
        method, path, headers = requests[0]
        self.assertEqual((method, path, headers["Host"]), ("HEAD", "/", HOST))
        for name in ("Cookie", "Authorization", "Origin", "X-Dashboard-Token"):
            self.assertNotIn(name, headers)
        self.assertEqual((report["scope"], report["source"]), ("public_https", "cloud"))
        self.assertEqual(report["findings"][0]["code"], "http_redirect")
        for private in (IP, "/private", "secret-value"):
            self.assertNotIn(private, json.dumps(report))
        self.assertEqual(bad["findings"][0]["code"], "tls_certificate_invalid")
        self.assertEqual(bad["checks"][3]["status"], "skipped")
