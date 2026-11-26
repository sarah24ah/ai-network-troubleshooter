# How the troubleshooter works

## Purpose

The first version investigates one HTTP or HTTPS target from the machine running the program. Its job is to produce observations that help you decide what to test next. A result belongs to a particular target, source machine, and moment in time.

The command-line entry point passes the target to the diagnostic runner. The runner collects structured results from the checks, passes those results to the rule analyzer, and returns a report for display and JSON storage. Network evidence stays separate from the explanation built from it.

## Components

| Component | Responsibility |
| --- | --- |
| `main.py` | Read command-line options, start a run, display findings, and save a report. |
| `diagnostics/target.py` | Validate and normalize the target URL. |
| `diagnostics/models.py` | Define the target and check-result structures shared by the modules. |
| `diagnostics/dns_check.py` | Resolve the hostname through the system resolver within a time budget. |
| `diagnostics/tcp_check.py` | Try the resolved addresses and record the selected reachable endpoint. |
| `diagnostics/tls_check.py` | Open a verified TLS connection for an HTTPS target. |
| `diagnostics/http_check.py` | Request the selected path and record the HTTP response headers’ status. |
| `diagnostics/runner.py` | Apply dependencies between checks and assemble the report. |
| `analyzer/rules.py` | Turn observed results into findings and next steps. |
| `lab/server.py` | Provide reproducible HTTP cases for learning and testing. |

## Target handling

Targets use HTTP or HTTPS. The parser rejects unsupported schemes and credentials embedded in URLs. The hostname, port, and request path are separated before any network operation.

The request may include a query string, but its values are redacted from the saved target description. Fragments are omitted. Paths are retained, so they still need review before sharing a report.

## Check dependencies

1. **DNS:** Obtain addresses for the hostname. Numeric addresses do not require a lookup.
2. **TCP:** Try resolved addresses until a connection succeeds or the stage cannot continue. Record the attempts and selected address.
3. **TLS:** For HTTPS, verify the certificate and hostname against Python’s trust configuration. For HTTP, record that TLS is not applicable.
4. **HTTP:** Send one GET request and record the returned status. Stop at headers and do not follow redirects.

When a prerequisite fails, dependent checks are marked `skipped`. A skipped check supplies no evidence about whether that downstream service would work independently.

TCP, TLS, and HTTP use separate connections, with the later connections pinned to the address selected by TCP. The hostname remains available for TLS verification and HTTP’s Host header. This prevents a fresh DNS lookup from silently switching the later checks to an unrelated address. It does not make the separate connections one continuous transaction; transient failures can still occur between them.

Each stage has its own timeout budget. DNS runs in a short-lived resolver process so a blocked system lookup can be stopped. TCP limits the number of addresses it attempts. The tool records observations from those attempts, not a guarantee about every address a service may publish.

## Evidence and findings

A check result records:

- A check name and status: `pass`, `fail`, or `skipped`.
- Elapsed time in milliseconds.
- A short summary.
- Structured evidence, such as resolved addresses, connection attempts, or an HTTP status.
- An error when the operation could not complete.

The rule analyzer adds findings with a code, severity, message, references to supporting checks, and a suggested next step. The overall outcome is `attention` when findings need investigation and `ok` otherwise.

The distinction between a check and a finding matters. An HTTP check that receives 404 has successfully obtained an HTTP response. Its finding still needs attention because the requested path was not found. A TCP timeout is different: no successful connection was established within the budget, and that observation alone cannot identify a firewall, a route, or the remote host as the cause.

When you retest after a change, compare the observations from the two reports. A successful retest establishes what worked during that test; it is not by itself proof that one particular change caused the recovery.

## Why the first version has no external dependencies

Python provides the required socket, TLS, HTTP, JSON, and testing functionality. Keeping the first version within the standard library makes setup easier and lets the core diagnostics run when an AI service is unreachable.

The initial code does not make model API calls. A later AI layer can consume the same evidence and explain it in natural language. That layer should identify the checks supporting each statement and say when the evidence is incomplete. It should not invent measurements or execute arbitrary commands.

## Current boundaries

- One explicitly supplied target per run.
- Direct network connections from the machine running the program.
- Normal certificate and hostname verification for HTTPS.
- No automatic redirects, login sessions, JavaScript execution, or full page rendering.
- No automatic network changes or remediation commands.
- No browser or proxy configuration emulation.
- Local reports; no upload to an AI service.

These boundaries make comparisons repeatable. If a browser works through a proxy but the diagnostic uses a direct connection, different results need investigation in that context.

## Evaluation

The local lab supplies successful responses, missing resources, service-unavailable responses, redirects, and delayed headers. Stopping the lab gives a connection-refusal scenario when nothing else owns the port. Tests also use controlled failures where reproducing a real network fault would be unreliable or disruptive.

For each evaluation, record the known condition, observed checks, generated finding, and whether the next step is supported. Track unsupported claims as defects even when the proposed cause happens to be correct. Additional real Windows runs and a broader fault matrix remain part of the project roadmap.

## Primary references

- [Python socket API](https://docs.python.org/3/library/socket.html): resolving addresses and opening network connections.
- [Python TLS API](https://docs.python.org/3/library/ssl.html): certificate verification, hostname checking, and TLS sockets.
- [Python HTTP client](https://docs.python.org/3/library/http.client.html): HTTP requests and responses.
- [Python unittest](https://docs.python.org/3/library/unittest.html): automated test discovery and assertions.
- [Python virtual environments](https://docs.python.org/3/library/venv.html): isolated project interpreters.
