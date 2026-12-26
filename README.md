# Masarlens

An educational Python project for investigating the question: **“Why can’t I open this website?”** It collects diagnostic evidence, identifies the step that failed, and recommends a useful next check.

[Open Masarlens on Render](https://ai-network-troubleshooter-dfqf.onrender.com/) · [Browser edition](https://sarah24ah.github.io/ai-network-troubleshooter/) · [Dashboard source](https://github.com/sarah24ah/ai-network-troubleshooter/tree/cloud-dashboard)

## Command-line version

The phase-two command-line version performs DNS, TCP, TLS, and HTTP checks and saves a JSON report. It uses Python’s standard library, so no extra Python packages or API keys are required. Explanations currently come from diagnostic rules; an AI explanation layer is planned for a later phase. The visual interface is available on the `cloud-dashboard` branch.

Run it on the computer whose connection you want to investigate. Its results describe that computer’s direct network connection at the time of the test.

## What it checks

<!-- Separate row groups keep GitHub tables free of alternating row shading. -->
<table>
  <thead>
    <tr>
      <th scope="col" align="left">Check</th>
      <th scope="col" align="left">Evidence collected</th>
      <th scope="col" align="left">What the result means</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td valign="top">DNS</td>
      <td valign="top">Addresses returned by the operating system’s resolver</td>
      <td valign="top">Whether the hostname could be resolved. A numeric IP address does not require DNS.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top">TCP</td>
      <td valign="top">Connection attempts and the selected IP address</td>
      <td valign="top">Whether a connection could open to the requested port.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top">TLS</td>
      <td valign="top">Certificate verification and negotiated TLS details for HTTPS</td>
      <td valign="top">Whether the selected endpoint completed a verified TLS connection for the requested hostname.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top">HTTP</td>
      <td valign="top">Response status and elapsed time</td>
      <td valign="top">Whether an HTTP response arrived and whether its status needs investigation.</td>
    </tr>
  </tbody>
</table>

The report includes check durations, errors, findings, and suggested next steps. An HTTP 404 or 503 means an HTTP server responded; the diagnostic rules flag the response for investigation without calling it a DNS or TCP failure. A timeout is reported as a timeout, with its cause left open when the evidence cannot establish it.

## Quick start on Windows

Install [Python](https://www.python.org/downloads/windows/) 3.11 or newer and [Git for Windows](https://git-scm.com/downloads/win), then open a new PowerShell window. If `python` is unavailable but `py` works, use `py` for the environment-creation command below.

```powershell
git clone https://github.com/sarah24ah/ai-network-troubleshooter.git
cd ai-network-troubleshooter
python -m venv .venv
.\.venv\Scripts\python.exe main.py https://example.com
```

The final command prints the findings and saves a report under `reports/`. A virtual environment keeps the project’s Python environment separate; using its executable directly means no PowerShell activation script is needed.

Already cloned the repository? Open PowerShell in that existing project folder and run `git pull --ff-only` to download the new files. Do not clone a second copy into the first one. See [Windows setup](docs/WINDOWS_SETUP.md) for the complete steps and common setup errors.

### Choose a timeout or report filename

```powershell
.\.venv\Scripts\python.exe main.py https://example.com --timeout 5 --output reports\example.json
.\.venv\Scripts\python.exe main.py --help
```

`--timeout` sets the time budget in seconds for each diagnostic stage; it is not a timeout for the entire run. Its default is 5 seconds, and it accepts values greater than 0 and at most 30 seconds. An explicit `--output` filename replaces an existing file at that path, so use a new filename when you want to preserve an earlier result.

On Linux or macOS, create the environment with `python3 -m venv .venv` and use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

## Try the local lab first

The lab gives you predictable results without depending on a public website. In one PowerShell window, start the server from the project folder:

```powershell
.\.venv\Scripts\python.exe -m lab.server --port 8000
```

Leave it running. In a second PowerShell window, open the same project folder and run:

```powershell
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/missing
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/error
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/redirect
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/slow --timeout 0.5
```

<table>
  <thead>
    <tr>
      <th scope="col" align="left">Lab scenario</th>
      <th scope="col" align="left">Expected interpretation</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td valign="top"><samp>/</samp> returns 200</td>
      <td valign="top">The service returned a successful HTTP response.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>/missing</samp> returns 404</td>
      <td valign="top">The server responded; investigate the requested path.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>/error</samp> returns 503</td>
      <td valign="top">The server responded with a service-unavailable status.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>/redirect</samp> returns 302</td>
      <td valign="top">A redirect was received. The tool reports it without following it.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>/slow</samp> with a half-second timeout</td>
      <td valign="top">The HTTP stage times out; the lab deliberately delays its response for two seconds.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top">Stop the lab with Ctrl+C, then rerun <samp>/</samp></td>
      <td valign="top">The TCP attempt should be refused if no other process is listening on that port.</td>
    </tr>
  </tbody>
</table>

The lab listens only on `127.0.0.1` and does not serve files from your computer. These HTTP examples intentionally skip TLS. Rerun the same target after correcting a fault and compare the new report with the old one.

## Run the automated tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use loopback services and controlled test doubles. They do not require a public website, a model account, or an API key. Windows instructions are provided, but a test pass on another operating system does not prove every Windows environment is configured correctly.

## Read the result

Every check has a status:

- **pass:** the check obtained its expected kind of evidence. An HTTP check can pass while its 404 or 503 status still needs attention.
- **fail:** the check could not complete successfully; inspect its error and evidence.
- **skipped:** the check does not apply or an earlier failure prevented it from running.

Findings connect this evidence to an explanation and a next step. The overall outcome is `ok` or `attention`.

<table>
  <thead>
    <tr>
      <th scope="col" align="left">Exit code</th>
      <th scope="col" align="left">Meaning</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td valign="top"><samp>0</samp></td>
      <td valign="top">The run completed without warning or error findings.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>1</samp></td>
      <td valign="top">The run completed and its findings need attention.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>2</samp></td>
      <td valign="top">Invalid input, an invalid option, or a setup/report-writing error prevented normal completion.</td>
    </tr>
  </tbody>
</table>

In PowerShell, inspect the most recent command’s exit code with `$LASTEXITCODE`.

## Scope and limitations

This version makes read-only diagnostic requests against one website or local service at a time. Use it for learning and authorized troubleshooting. It does not change network configuration, scan a range of ports, or automatically repair a problem.

The checks use direct connections. Browser proxy settings, browser DNS behavior, sign-in cookies, JavaScript, and application-specific authentication are not reproduced. Redirects are reported without being followed, and the HTTP stage stops after receiving headers. A successful response does not prove that the complete page renders or that every browser request works.

TCP, TLS, and HTTP use separate connections to the IP selected by the TCP check. Conditions may change between checks, and a reachable address does not prove every address for the hostname works. The report records only what this run observed.

URL query values are redacted from saved reports, and URL fragments are omitted. Paths, hostnames, and IP addresses can still be sensitive; review a report before sharing it. Reports are excluded from Git by default. The application does not send reports to an AI service in this version.

## Project layout

<table>
  <thead>
    <tr>
      <th scope="col" align="left">Path</th>
      <th scope="col" align="left">Purpose</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td valign="top"><samp>main.py</samp></td>
      <td valign="top">Command-line entry point and report output.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>diagnostics/</samp></td>
      <td valign="top">Target parsing, evidence models, checks, and the diagnostic runner.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>analyzer/rules.py</samp></td>
      <td valign="top">Explanations based on measured evidence.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>lab/server.py</samp></td>
      <td valign="top">Reproducible local HTTP scenarios.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>tests/</samp></td>
      <td valign="top">Automated checks for behavior and error cases.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>docs/</samp></td>
      <td valign="top">Windows setup and architecture explanations.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>reports/</samp></td>
      <td valign="top">Generated reports, excluded from version control.</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <td valign="top"><samp>requirements.txt</samp></td>
      <td valign="top">Documents that this version has no third-party Python dependencies.</td>
    </tr>
  </tbody>
</table>

See [Architecture](docs/ARCHITECTURE.md) to understand the flow and the evidence format.

## Development roadmap

- [x] Implement DNS, TCP, TLS, and HTTP checks.
- [x] Save each check’s evidence, duration, and error in JSON.
- [x] Add rules that describe failures and suggest the next check.
- [x] Provide a local lab with reproducible HTTP faults and automated tests.
- [ ] Run the tool on the intended Windows computer and record lab results.
- [ ] Add AI explanations that refer to individual checks and flag missing evidence.
- [x] Add a visual interface on the `cloud-dashboard` branch.
- [ ] Evaluate diagnoses against additional known faults and document the results.

The next milestone is to run the local lab, compare each report with the known condition, and record any incorrect diagnosis or unsupported claim before adding AI-generated explanations.
