# Masarlens local troubleshooting lab

Run these commands from the project folder after creating the virtual environment.
The lab binds to `127.0.0.1` and serves fixed responses. It does not expose your
files or change your network configuration.

## Start the service

In the first PowerShell window:

```powershell
.\.venv\Scripts\python.exe -m lab.server
```

Keep that window open. In a second PowerShell window, open the same project
folder and run one of these commands:

```powershell
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/missing
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/error
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/redirect
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/slow --timeout 0.5
```

| Scenario | Expected evidence | What it means |
| --- | --- | --- |
| `/` | HTTP 200 | This request received a successful HTTP response. |
| `/missing` | HTTP 404 | The server answered; the requested page was not found. |
| `/error` | HTTP 503 | The server answered with a service-unavailable response. |
| `/redirect` | HTTP 302 | The server returned a redirect. The diagnostic does not follow it. |
| `/slow --timeout 0.5` | HTTP response timeout | The lab waits two seconds before sending headers. A timeout by itself does not identify the cause on another network. |

For a connection-refused scenario, stop the first window with **Ctrl+C**, then
repeat the request to `/`. A TCP connection should be refused if no other process
is using that port. Restart the lab and repeat the same request to verify recovery.

If port 8000 is already occupied, start the lab with `--port 8001` and use 8001
in the target URLs. On macOS or Linux, use `.venv/bin/python` in place of the
Windows executable path.

The automated tests also exercise DNS failures and untrusted TLS certificates
without contacting a public website. The lab itself uses HTTP; HTTPS validation
is exercised separately in the tests.
