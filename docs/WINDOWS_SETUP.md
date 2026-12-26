# Masarlens on Windows

This guide takes you from the GitHub files to your first diagnostic report. Use PowerShell for these commands. You do not need administrator access for the project commands, and you do not need to change PowerShell’s execution policy.

## 1. Check Python and Git

```powershell
python --version
git --version
```

Use Python 3.11 or newer. If PowerShell says Python was not found, also try:

```powershell
py --version
```

If neither command finds Python, install it from the [official Python Windows downloads page](https://www.python.org/downloads/windows/). Install Git from [Git for Windows](https://git-scm.com/downloads/win) if `git --version` fails. After an installation, close PowerShell and open a fresh window so it can see changes to the executable search path.

Visual Studio Code is optional for running the tool. You can install it from [the official download page](https://code.visualstudio.com/download) when you want to read or edit the source.

## 2. Download the project

Choose a folder for your projects. For example, these commands create a `Projects` folder under your Windows user folder and download the repository there:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\Projects"
Set-Location "$env:USERPROFILE\Projects"
git clone https://github.com/sarah24ah/ai-network-troubleshooter.git
Set-Location ai-network-troubleshooter
```

If you already cloned it, open that existing folder instead and update it:

```powershell
git pull --ff-only
```

If Git reports local changes or a conflict, keep those files and inspect the message before proceeding. Do not delete your work to make the update succeed.

Confirm that you are in the correct folder:

```powershell
Get-Location
Get-ChildItem
```

You should see `main.py`, `README.md`, and the `diagnostics` folder.

## 3. Create the project’s Python environment

```powershell
python -m venv .venv
```

If your working Python command is `py`, use this command instead:

```powershell
py -m venv .venv
```

Now check the interpreter inside the environment:

```powershell
.\.venv\Scripts\python.exe --version
```

All subsequent examples call this executable directly. Activation is optional, so there is no need to run `Activate.ps1` or change execution policies.

This version uses only Python’s built-in libraries. You do not need to install Requests, Streamlit, an AI SDK, or test packages. `requirements.txt` records this dependency decision.

## 4. Run the tests

From the project folder:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The command reports individual results and ends with `OK` when the test suite passes. If it reports an error, retain the output so the failing test can be investigated.

## 5. Start a known-good local service

In the first PowerShell window:

```powershell
.\.venv\Scripts\python.exe -m lab.server --port 8000
```

Leave this window running. Open a second PowerShell window and enter the project folder. If you used the example folder above:

```powershell
Set-Location "$env:USERPROFILE\Projects\ai-network-troubleshooter"
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/
```

The HTTP result should be 200. The DNS stage recognizes the numeric IP without performing a name lookup, and TLS is skipped because this URL uses HTTP.

Try a missing page:

```powershell
.\.venv\Scripts\python.exe main.py http://127.0.0.1:8000/missing
```

The expected finding is a 404 response: the server responded, but the requested resource was not found. This is a completed diagnostic with an attention finding, so exit code `1` is expected.

Stop the server with **Ctrl+C in the first window**, then repeat the first diagnostic in the second window. If nothing else is listening on port 8000, the tool should report a refused TCP connection. Start the server again and rerun it to verify the changed result.

## 6. Check a website

```powershell
.\.venv\Scripts\python.exe main.py https://example.com
```

Public website results depend on your network and the remote service. A failed run can be a useful diagnostic result; it does not necessarily mean the program is broken.

To choose a report filename:

```powershell
.\.venv\Scripts\python.exe main.py https://example.com --output reports\example-check.json
```

To view the report:

```powershell
Get-Content reports\example-check.json
```

Use a different filename for a second run if you want to compare the two reports.

## Common setup problems

| Message or symptom | What to check |
| --- | --- |
| `python` opens the Store or says it was not found | Try `py --version`. If that also fails, install Python and open a new PowerShell window. |
| `git` is not recognized | Install Git for Windows and open a new PowerShell window. |
| `.\.venv\Scripts\python.exe` is not recognized | Check that you are in the project folder and that environment creation succeeded. |
| `can't open file ... main.py` | Use `Get-ChildItem` to check the current folder; enter the cloned repository before running the command. |
| The lab says its address or port is already in use | Stop the earlier lab instance, or start with `--port 8001` and use port 8001 in the diagnostic URL. |
| The local lab gets a refused connection | Check that the lab is still running in the other window and that the URL’s port matches it. |
| A website certificate check fails | Read the finding. Verify the hostname and the computer’s clock; do not disable certificate verification to make the report pass. |
| Tests pass but a public website fails | Review the observed DNS, TCP, TLS, and HTTP results. The tests check program behavior using controlled conditions, not your internet connection. |

## Updating later

From the project folder:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Keep generated reports locally unless you deliberately choose to share one. Review paths, hostnames, and IP addresses before sharing a report.

Reference: [Python’s virtual environment documentation](https://docs.python.org/3/library/venv.html).
