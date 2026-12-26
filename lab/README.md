# Masarlens local troubleshooting lab

The dashboard launches a private copy of this lab on a free port. Choose **Local lab** to use it. For command-line practice, you can run a separate copy in PowerShell from the project folder.

```powershell
py -3 -m lab.server --port 8000
```

Leave it running. In a second PowerShell window in the same folder, try the following cases.

```powershell
py -3 main.py http://127.0.0.1:8000/
py -3 main.py http://127.0.0.1:8000/missing
py -3 main.py http://127.0.0.1:8000/error
py -3 main.py http://127.0.0.1:8000/redirect
py -3 main.py http://127.0.0.1:8000/slow --timeout 0.5
```

The first four requests should return 200, 404, 503 and 302 respectively. The last request should time out while waiting for headers. Raise the timeout to five seconds to see the delayed 200 response.

Press **Ctrl+C** in the first window to stop the standalone server, then repeat the first diagnostic. Expect a refused connection if nothing else is listening on that port. Restart the lab to verify recovery. If 8000 is already occupied, choose a different port in both windows.

The lab binds only to `127.0.0.1` and serves fixed HTTP responses. It does not serve project files. The dashboard reserves the **Local lab** label for its own built-in instance. A separately started server appears as a normal live target.

For macOS or Linux, replace `py -3` with `python3`. If Windows recognizes only `python`, use that command instead.
