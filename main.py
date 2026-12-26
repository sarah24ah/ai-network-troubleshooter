"""Command-line entry point: python main.py https://example.com"""

import sys

if sys.version_info < (3, 11):
    print("Python 3.11 or newer is required. Check python --version.", file=sys.stderr)
    raise SystemExit(2)

import argparse
import json
import math
import os
from pathlib import Path
import tempfile
from datetime import datetime, timezone
from uuid import uuid4

from diagnostics.runner import run_diagnostics


def _timeout(value: str) -> float:
    try:
        seconds = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("Use a number of seconds, such as 5.") from None
    if not math.isfinite(seconds) or not 0 < seconds <= 30:
        raise argparse.ArgumentTypeError("Timeout must be greater than 0 and at most 30 seconds.")
    return seconds


def save_report(report: dict, destination: Path) -> None:
    """Write complete JSON atomically, so interruptions do not leave partial reports."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination.parent,
                                         prefix=".report-", suffix=".tmp", delete=False) as output:
            temp_path = Path(output.name)
            json.dump(report, output, indent=2, ensure_ascii=True, allow_nan=False)
            output.write("\n")
        os.replace(temp_path, destination)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Masarlens collects DNS, TCP, TLS, and HTTP evidence for one website or local service."
    )
    parser.add_argument("url", help="HTTP(S) URL or hostname; HTTPS is assumed when the scheme is omitted.")
    parser.add_argument("--timeout", type=_timeout, default=5.0, metavar="SECONDS",
                        help="Time budget for each stage, greater than 0 and at most 30 (default: 5).")
    parser.add_argument("--output", type=Path, metavar="FILE", help="JSON report filename; replaces this file if it exists.")
    args = parser.parse_args(argv)
    print("Masarlens is running read-only diagnostic checks (one target, direct connection)...", flush=True)
    try:
        report = run_diagnostics(args.url, args.timeout)
        destination = args.output or Path("reports") / (
            datetime.now(timezone.utc).strftime("Masarlens-%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8] + ".json"
        )
        save_report(report, destination)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(f"\nTarget: {report['target']['url']}")
    print(f"Result: {report['outcome'].upper()}\n")
    for check in report["checks"]:
        print(f"[{check['status'].upper():7}] {check['name'].upper():4} {check['summary']} ({check['duration_ms']:.1f} ms)")
    for finding in report["findings"]:
        print(f"\n{finding['severity'].upper()}: {finding['message']}")
        print(f"Next step: {finding['next_step']}")
    print(f"\nJSON report: {destination.resolve()}")
    print("Measurements are from this computer. AI explanations are planned for a later phase.")
    return 0 if report["outcome"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
