# Masarlens

When a website won’t open, which step failed? This Python dashboard checks one hostname or URL, shows the evidence from each stage and recommends what to try next. A command-line interface produces the same diagnostic findings.

**Python 3.11+ · Flask and Gunicorn for hosting · No API keys**

Project by [@sarah24ah](https://github.com/sarah24ah) · [Open the browser dashboard](https://sarah24ah.github.io/ai-network-troubleshooter/)

Explanations come from transparent rules in [analyzer/rules.py](analyzer/rules.py). This version does not call a language model. All interface assets are bundled, and you can use the local lab offline.

## Timing and connection details

The search box opens empty. Enter a public hostname or choose a listed target. Expand a result to inspect IPv4 and IPv6 counts, the remaining certificate lifetime and the time used to receive headers. Each detail appears only when the test can measure it.

For successful HTTPS checks, a small [machine learning model](web/timing.js) compares stage durations with labelled synthetic examples. It can suggest a step to investigate. The model runs in the browser and never trains on visitor traffic. A timing estimate does not change a measured finding, an HTTP status or the exported JSON. See [model limits and tests](docs/ARCHITECTURE.md#timing-model).

## GitHub Pages edition

The [browser edition](pages/README.md) supports live public DNS queries using Google Public DNS. It also checks HTTPS response headers for the published project and the GitHub API. TCP and TLS timings appear only when available. Demo scenarios are separate from browser measurements. Browser exports use the source `browser`.

## Full service with Flask

Open the [Render dashboard](https://ai-network-troubleshooter-dfqf.onrender.com/), enter a public hostname such as `example.com` and select **Run diagnostics**. Choose an **Approved target** for a detailed report. Switch to **Demo** to explore six simulated outcomes without making a diagnostic request. Expand a check to inspect its evidence, reopen earlier results through **History**, or choose **Export JSON**.

Public checks use Google Public DNS, one TCP connection on port 443, verified TLS and an HTTPS HEAD request to the homepage. These checks show where a request stopped. A site may block automated traffic or HEAD requests even when it opens in a browser. Use ASCII or Punycode names. Only enter public hostnames you have permission to check.

Detailed reports remain available for the project’s GitHub Pages site and the Render service itself. Operators can add authorized sites. To troubleshoot a particular computer’s connection, use the local edition.

The [deployment guide](docs/CLOUD_SETUP.md) covers the [Render Blueprint](render.yaml), target configuration, release checks and rollback. The [cloud entry point](cloud_app.py) is separate from the local lab.

## Start locally on Windows

1. Extract the whole ZIP into a new folder. Open the folder containing `dashboard.py`.
2. Check `py --version` in PowerShell. If you need Python, follow [Windows setup](docs/WINDOWS_SETUP.md).
3. Double-click **Start_Dashboard.bat** or run the following command from that folder.

```powershell
py -3 dashboard.py
```

Keep the terminal open. The app opens your default browser and prints the dashboard address. Press **Ctrl+C** in the terminal to stop both the dashboard and lab. If your Python command is `python`, use `python dashboard.py`. On macOS or Linux, use `python3 dashboard.py`.

## Try a three-minute local investigation

1. In **Live test**, select **Working service**. A real local request should return HTTP 200.
2. Open **Local lab** and select **Missing page**. TCP still connects and HTTP returns 404. The path needs attention even though the service answered.
3. Choose **Delayed response**. The lab takes two seconds to return headers. With the preset half-second timeout, HTTP should fail. Change **Stage timeout** to five seconds and select **Run diagnostics** to verify recovery.
4. Compare both runs in **History**. Select any check to inspect its evidence, or use **Export JSON** to save the current report.

To investigate your own service, enter a hostname or full HTTP(S) URL and select **Run diagnostics**. A bare hostname uses HTTPS. Include the scheme for plain HTTP and use the full path to test a specific page.

## Know the source of a result

- **Live · Public HTTPS** reports an availability check from Render. Exports include `scope: public_https` and omit destination addresses, headers and response contents.
- **Live · Cloud server** measures the hosting server’s connection to an approved site. The visitor’s device and home network are outside that test.
- **Live result** measures a direct connection from the computer running Python to your chosen service.
- **Live · Local lab** measures a controlled server on this computer. Five presets cover a working service, a missing path, an unavailable service, a redirect and a delayed response.
- **Demo data** uses six simulated examples, including DNS failure, a refused connection and an expired certificate. Selecting one starts no network diagnostic.

Dashboard exports identify the source as `cloud`, `live`, `local_lab` or `demo`. Demo reports have no measurement timestamp. History keeps the ten most recent live reports in this tab’s memory. Refresh to clear it. The dashboard writes a report only when you choose to export one.

## Interpret the evidence from detailed checks

- **DNS resolution** returns addresses from the system resolver. An IP literal needs no lookup.
- **TCP connection** tries up to eight resolved addresses on one port and stops at the first connection.
- **TLS certificate** checks trust and hostname for HTTPS. Plain HTTP skips this step.
- **HTTP response** records the result of a GET through the response headers. A 404 or 503 counts as a received response and raises an attention finding.

A skipped stage has no independent result. A timeout identifies where the time budget ran out. It cannot by itself establish a firewall, routing or server fault.

## Command line

```powershell
py -3 main.py https://example.com
py -3 main.py https://example.com --timeout 5 --output reports\example.json
py -3 main.py --help
```

The CLI saves JSON under `reports/` by default. An explicit output path replaces an existing file. Each stage has a separate timeout, five seconds by default and up to thirty seconds. Exit code `0` means no warning or error, `1` means a completed run needs attention, and `2` indicates invalid input or a setup or output error.

## Scope and privacy

Use the tool only for services you have permission to check. Both local servers bind to `127.0.0.1`. Keep both local. Use the restricted Flask entry point for public deployments.

Detailed checks use separate connections to the IP selected by TCP. Public availability checks reuse a single connection. They do not follow redirects, render pages, copy browser proxy settings, send sign-in cookies or change network configuration. A successful header response cannot establish that an entire page works.

The cloud API accepts a hostname or its HTTPS root URL. The server chooses the page. On new deployments, operators must explicitly enable public availability checks with `PUBLIC_HTTPS_CHECKS=on`. The local edition sends query strings to the target and masks them in reports. Fragments are omitted. Avoid credentials and sensitive URLs. Review the hostname, path, addresses and system details before sharing an export.

## Development and validation

```powershell
py -3 -m unittest discover -s tests -v
```

The test suite uses local sockets and controlled test doubles. The desktop app uses the standard library alone. Installing the optional cloud dependencies enables the Flask API tests. The [validation notes](docs/VALIDATION.md) describe tested cases, expected outcomes and the remaining Windows checks.

- [Windows setup](docs/WINDOWS_SETUP.md) covers Python installation, first launch and common errors.
- [Architecture](docs/ARCHITECTURE.md) explains the dashboard, CLI, evidence model and rule engine.
- [Standalone lab](lab/README.md) documents the optional command-line exercises.
