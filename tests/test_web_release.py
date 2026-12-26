"""Regression checks for the shared input, parallel DNS and the optional model."""
import importlib.util
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from diagnostics._network import Deadline
from public_https import _resolve

ROOT = Path(__file__).resolve().parents[1]


class WebReleaseTests(unittest.TestCase):
    def test_input_starts_empty(self):
        from html.parser import HTMLParser
        inputs = []

        class Parser(HTMLParser):
            def handle_starttag(self, tag, attrs):
                if tag == "input" and dict(attrs).get("id") == "target":
                    inputs.append(dict(attrs))

        Parser().feed((ROOT / "web/index.html").read_text(encoding="utf-8"))
        self.assertEqual(len(inputs), 1)
        self.assertEqual(inputs[0].get("value", ""), "")
        self.assertEqual(inputs[0]["placeholder"], "enter the link here")
        self.assertIn("required", inputs[0])

    def test_parallel_queries_keep_one_budget_and_ipv4_first(self):
        barrier = threading.Barrier(2, timeout=2)
        budget = Deadline(4)

        def reply(host, kind, deadline):
            self.assertIs(deadline, budget)
            barrier.wait()
            record = (1, "93.184.216.34") if kind == "A" else (28, "2606:4700:4700::1111")
            return {"Status": 0, "TC": False, "Answer": [{"type": record[0], "data": record[1]}]}

        with patch("public_https._query", side_effect=reply):
            result = _resolve("example.org", budget)
        self.assertEqual([item["ip"] for item in result], ["93.184.216.34", "2606:4700:4700::1111"])

    @unittest.skipUnless(importlib.util.find_spec("flask"), "Cloud dependencies required")
    def test_cloud_serves_model_and_brand(self):
        from cloud_app import create_app
        client = create_app().test_client()
        with client.get("/") as response:
            self.assertIn(b"<title>Masarlens</title>", response.data)
            self.assertIn(b'src="/timing.js"', response.data)
        with client.get("/timing.js") as response:
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"masarlensTiming", response.data)
            self.assertIn("javascript", response.mimetype)
