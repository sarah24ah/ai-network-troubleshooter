# How the troubleshooter works

The dashboard and command line call the same `run_diagnostics` function in [diagnostics/runner.py](../diagnostics/runner.py). This keeps measured evidence separate from the rules that interpret it.

## Hosted service

[cloud_app.py](../cloud_app.py) serves the same dashboard through Flask and Gunicorn. Its configuration endpoint returns approved hostnames and demo examples. Public requests cannot start a lab or configure a port or path. Client-side controls reflect these limits, and the server enforces them independently.

The [cloud policy](../cloud_policy.py) separates operator-approved names from optional public availability checks. [Public HTTPS](../public_https.py) asks Google Public DNS for A and AAAA answers, validates the entire set and pins one address for a single verified HEAD request. It shares the four-stage report format and analysis rules. Its `public_https` scope excludes raw addresses, response headers and bodies.

For approved sites the policy rebuilds an operator-selected URL. The shared runner calls the cloud address policy after resolution and before TCP. The check rejects the whole result if any address is restricted. Later connections use the validated IP, with the original name retained for TLS and HTTP. The CLI and desktop server omit this optional policy, so the local lab remains usable.

Cloud JSON reports identify their source as `cloud`. They omit the runtime version and operating system. See the [deployment guide](CLOUD_SETUP.md) for rate limits, request controls and operational boundaries.

## Local interfaces

**Desktop dashboard.** [dashboard.py](../dashboard.py) serves the files in [web/](../web/) and runs a private copy of [lab/server.py](../lab/server.py). Both listen on separate loopback ports. The dashboard opens the default browser and prints its own address. The lab supplies controlled HTTP responses and serves no files.

The browser loads the lab address, a per-process request token and six examples from `GET /api/config`. Choosing a demo changes only the displayed example. [lab/samples.py](../lab/samples.py) constructs synthetic checks with reserved example names and addresses, then uses the normal rules for interpretation.

For a live test the browser sends one JSON object with `target` and `timeout` to `POST /api/run`. The handler checks the local host, origin, request token, content type, size and fields. A nonblocking lock limits the app to one active run. Static assets and the guide remain available. Invalid input or a server error produces a message. The UI never substitutes a demo for an unsuccessful live request.

The app is intended for one user on a trusted computer. Loopback binding and browser request checks do not authenticate other processes on the computer. Do not publish the server, forward its port or use it as a shared network service.

**Command line.** [main.py](../main.py) accepts a target, an optional stage timeout and an optional output path. It calls the runner directly, prints the result and writes a JSON file using an atomic replacement. The dashboard does not read these files.

## Measurements

1. [Target parsing](../diagnostics/target.py) normalizes HTTP(S) URLs and hostnames. It rejects unsupported schemes and embedded credentials. Bare hostnames default to HTTPS. Queries travel with the request but are masked in the report. Fragments are omitted.
2. [DNS](../diagnostics/dns_check.py) uses a short-lived Python process for system resolution. The runner can stop the process when the budget expires. Numeric IPs bypass the lookup.
3. [TCP](../diagnostics/tcp_check.py) tries up to eight addresses on the selected port and records the attempts. The first successful address is used for the remaining stages.
4. [TLS](../diagnostics/tls_check.py) checks HTTPS trust and hostname on a new connection. HTTP targets skip this stage.
5. [HTTP](../diagnostics/http_check.py) opens another connection to the same IP, verifies TLS again for HTTPS, sends one GET and stops after receiving headers. It retains the original hostname for certificate checks and the Host header. It never follows redirects.

Each stage gets its own time budget. A failed prerequisite skips dependent checks. Separate connections allow later conditions to differ from earlier observations. Testing one selected address cannot establish the state of every endpoint.

## Interpreting and saving evidence

[diagnostics/models.py](../diagnostics/models.py) represents each check with a name, status, duration, summary, evidence and optional error. [analyzer/rules.py](../analyzer/rules.py) produces findings with a severity, code, message, linked check IDs and next step. A failed check or a warning or error finding makes the overall outcome `attention`.

HTTP 404 illustrates the distinction. HTTP passed as a measurement because the server returned headers. The finding flags a missing resource. In contrast, if the TCP connection is refused, the HTTP check is skipped and the tool has no HTTP status to interpret.

The CLI retains the original version 1 report format. The desktop dashboard adds a `source` field to its measured reports. It assigns `local_lab` to the built-in HTTP service and `live` to other live targets. The browser marks an earlier report as previous when the input changes. History contains up to ten reports in memory, without the original query values. The user decides which reports to download.

A demo export is a smaller teaching example with `source` set to `demo`, a scenario label and a null start time. No measurements, collector identity or live timestamps are generated for it. A future model-based explanation layer could consume the evidence, but the current rule engine works entirely offline.

## Technical references

- [Python socket API](https://docs.python.org/3/library/socket.html)
- [TLS and certificate verification](https://docs.python.org/3/library/ssl.html)
- [HTTP client](https://docs.python.org/3/library/http.client.html)
- [HTTP server](https://docs.python.org/3/library/http.server.html)
- [Test discovery](https://docs.python.org/3/library/unittest.html)
