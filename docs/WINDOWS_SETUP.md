# Masarlens on Windows

You need Python 3.11 or newer, a recent browser such as Edge, and the extracted project. Git, Node.js, a virtual environment and pip installs are unnecessary. The dashboard runs as a local Python process. It loads no model into memory.

## 1. Extract the ZIP

Right-click the ZIP in File Explorer and select **Extract All**. Choose a fresh folder, separate from any existing project checkout. Open the extracted folder until you see **Start_Dashboard.bat**, **dashboard.py**, **main.py** and the **web** folder together.

To open PowerShell in this folder, click the File Explorer address bar, type `powershell` and press Enter. Leave the project files together.

## 2. Check or install Python

In PowerShell, run the following command.

```powershell
py --version
```

If the command is unavailable, try `python --version`. If either prints Python 3.11 or newer, continue to step 3.

If Python is missing or too old, use the [official Windows downloads](https://www.python.org/downloads/windows/).

1. Choose the **Python install manager**, download its MSIX installer, open it and choose **Install**.
2. Close PowerShell and reopen it in the extracted project folder.
3. Install Python 3.13 and verify it with the following commands.

```powershell
py install 3.13
py -3.13 --version
```

If an older launcher treats `install` as a filename, use `pymanager install 3.13` with the install manager. Alternatively, choose a standard Python 3.13 **Windows installer** for your system type from the official page. For a standard installer, select **Add python.exe to PATH** if offered, then **Install Now**. Reopen PowerShell and check the version again.

## 3. Launch the dashboard

Double-click **Start_Dashboard.bat**. It looks for a compatible Python interpreter and starts the dashboard. You can also launch it directly in PowerShell.

```powershell
py -3 dashboard.py
```

If only `python` works, run `python dashboard.py`. If you have several Python versions, you can explicitly select the installed one with `py -3.13 dashboard.py`.

A terminal prints two local addresses. Your browser should open **Masarlens** automatically. Otherwise copy the complete address on the **Masarlens Dashboard** line, including the port, into Edge or Chrome. The **Local lab** line points to a separate test service. Ports may change when you restart the app.

Keep the terminal open. Closing a tab leaves the Python process running. To stop both servers, select the terminal and press **Ctrl+C**. If a batch prompt asks whether to terminate, type **Y** and press Enter.

## 4. Try a real local check

1. Choose **Working service** in the Local test lab panel. You should see **Live · Local lab** and **HTTP 200**. The IP is supplied directly, so DNS needs no lookup. TLS is skipped for this plain HTTP service.
2. Open **Local lab** and choose **Service unavailable**. Look for HTTP 503, a connected TCP stage and a recommendation. These results come from actual requests to your local server.
3. Select **Demo** and choose **Expired certificate**. The simulated TLS failure blocks HTTP. The demo banner and exported JSON identify this example as simulated.
4. Return to **Live test**, enter an authorized hostname or URL, then select **Run diagnostics**. Each stage can take up to the selected timeout. Expand the rows for the evidence.

History is temporary. Use **Export JSON** before refreshing or closing the tab to keep a report. Your browser controls the download location.

## Troubleshooting

- **Python opens the Microsoft Store.** Try `py --version` and finish the installation in step 2 if needed.
- **The launcher closes immediately.** Open PowerShell in the folder and run the launch command there to see the error. Use `Get-ChildItem` to confirm you can see `dashboard.py`.
- **A file or module is missing.** Extract the full ZIP again into a fresh folder. Opening `web/index.html` directly cannot run the Python checks.
- **A browser tab cannot connect.** Check that the terminal is still running. Open its latest Dashboard URL exactly as printed, including `http://127.0.0.1` and the port. Avoid a bookmarked address from a previous run.
- **The default browser does not open.** Run `py -3 dashboard.py --no-browser` and paste the printed Dashboard URL into your browser.
- **A port is occupied.** Run `py -3 dashboard.py --port 0` to select a free port automatically.
- **A site fails but the lab works.** Review the failed stage, verify the hostname and compare proxy or VPN settings. Keep certificate verification enabled.
- **A test is already running.** Wait for the other tab’s test to finish. Only one diagnostic runs at a time.

## Optional checks for development

```powershell
py -3 -m unittest discover -s tests -v
py -3 main.py --help
```

The tests use local services and test doubles. Read the [validation notes](VALIDATION.md) for the manual browser checklist. Python’s [Windows guide](https://docs.python.org/3/using/windows.html) covers the install manager in more detail.
