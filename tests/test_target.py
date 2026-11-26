"""Validate target boundaries before network operations occur."""

import unittest

from diagnostics.target import parse_target


class TargetTests(unittest.TestCase):
    def test_bare_hostname_defaults_to_https(self):
        target = parse_target("example.test")
        self.assertEqual((target.scheme, target.host, target.port), ("https", "example.test", 443))

    def test_http_custom_port_and_path(self):
        target = parse_target("http://127.0.0.1:8080/help?view=short#section")
        self.assertEqual(target.port, 8080)
        self.assertEqual(target.request_path, "/help?view=short")
        self.assertNotIn("#", target.display_url)
        self.assertNotIn("view=short", target.display_url)

    def test_bare_hostname_with_url_in_query_defaults_to_https(self):
        target = parse_target("example.test/?next=https://other.example/path")
        self.assertEqual(target.host, "example.test")
        self.assertEqual(target.scheme, "https")
        self.assertEqual(target.request_path, "/?next=https://other.example/path")
        self.assertNotIn("other.example", target.display_url)

    def test_ipv6_literal(self):
        target = parse_target("http://[::1]:8080/")
        self.assertEqual(target.host, "::1")
        self.assertEqual(target.authority, "[::1]:8080")

    def test_invalid_inputs_are_rejected(self):
        cases = [
            "",
            "ftp://example.test/file",
            "file:///etc/hosts",
            "https://user:password@example.test/",
            "https://example.test:0/",
            "https://example.test:65536/",
            "https://example.test:not-a-port/",
            "https:///missing-host",
            "https://example.test/\r\nInjected: value",
            "https://exa mple.test/",
        ]
        for value in cases:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_target(value)


if __name__ == "__main__":
    unittest.main()
