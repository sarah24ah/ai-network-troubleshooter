"""Exercise the command a user actually runs and its saved JSON report."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tests.support import local_http_server, url_for


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, str(ROOT / "main.py"), *arguments],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )

    def test_healthy_run_saves_readable_json(self):
        with TemporaryDirectory() as temporary, local_http_server() as server:
            output = Path(temporary) / "healthy.json"
            completed = self.run_cli(url_for(server), "--output", str(output))
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["outcome"], "ok")

    def test_http_error_saves_evidence_and_returns_attention(self):
        with TemporaryDirectory() as temporary, local_http_server() as server:
            output = Path(temporary) / "missing.json"
            completed = self.run_cli(url_for(server, "/missing"), "--output", str(output))
            self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["outcome"], "attention")

    def test_invalid_url_is_usage_error_and_has_no_traceback(self):
        completed = self.run_cli("file:///etc/hosts")
        self.assertEqual(completed.returncode, 2)
        self.assertNotIn("Traceback", completed.stderr)

    def test_invalid_timeout_is_usage_error(self):
        for timeout in ["0", "-1", "nan", "inf"]:
            with self.subTest(timeout=timeout):
                completed = self.run_cli("http://127.0.0.1/", "--timeout", timeout)
                self.assertEqual(completed.returncode, 2)
                self.assertNotIn("Traceback", completed.stderr)


if __name__ == "__main__":
    unittest.main()
