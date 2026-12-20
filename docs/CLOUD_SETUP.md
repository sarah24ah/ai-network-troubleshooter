# Host the dashboard on Render

The cloud edition runs one Flask web service with Gunicorn. Visitors use a browser. A hosted measurement originates on the server and cannot diagnose a visitor’s Wi-Fi, private DNS or local firewall.

## Deploy from a release branch

For this project, [open the Render deployment for `cloud-dashboard`](https://render.com/deploy?repo=https://github.com/sarah24ah/ai-network-troubleshooter/tree/cloud-dashboard). Check that the preview lists a single free Python web service and no other resources. For a no-charge deployment, use a free workspace without a payment method. Bandwidth and build overages can incur charges when billing is enabled. A free service can sleep after 15 minutes of inactivity and take about a minute to resume.

1. Confirm that the release branch contains `cloud_app.py`, `web/`, `render.yaml` and `requirements-cloud.txt` at the project root.
2. In the Render dashboard, create a **Blueprint**. Connect the repository and choose the branch containing these files. Set the Blueprint path to `render.yaml`.
3. Review the proposed web service. The included configuration requests the free plan and disables automatic deploys. Check plan availability and any applicable workspace usage charges before proceeding.
4. Deploy and wait for the health check to pass. Open the assigned HTTPS address. The first request after inactivity can take longer while the service starts.
5. Run the release checks below before sharing the address.

Use the [Render Blueprint specification](https://render.com/docs/blueprint-spec) for configuration details. The [free service guide](https://render.com/docs/free) describes instance limits and inactivity behavior.

### Manual web service settings

If using **New Web Service** instead of a Blueprint, choose Python and the same release branch. The repository includes a `.python-version` file selecting Python 3.13.

Use this build command.

```sh
pip install -r requirements-cloud.txt
```

Use this start command.

```sh
gunicorn cloud_app:app --bind 0.0.0.0:$PORT --workers 1 --worker-class gthread --threads 6 --timeout 45 --no-control-socket
```

Set the health check path to `/healthz`. Use one instance, choose the free plan and disable automatic deploys. Do not launch `dashboard.py` on the public service. That entry point starts the local desktop lab.

## Public availability, approved targets and origin

Render supplies `RENDER_EXTERNAL_HOSTNAME`. The application uses this public hostname as its first approved target and expects requests from its HTTPS origin. The web service can therefore check its own home page. It does not run network tests automatically.

The Blueprint adds `sarah24ah.github.io` to `APPROVED_HOSTS`. This name maps to the fixed path `/ai-network-troubleshooter/` for the portfolio site. Other approved names use the root path. For a manual deployment, set the same environment variable to enable this site. Forks should remove or replace this setting and update project links before deploying.

- **PUBLIC_HTTPS_CHECKS** enables public availability checks only when set to `on`. Omit the setting or use `off` to restore approved targets only. The service always decides the report type. The browser cannot request a detailed report for an unlisted domain.
- **APPROVED_HOSTS** is an optional comma-separated list of additional hostnames you own or have permission to test. Use lowercase ASCII DNS names without paths, wildcards, credentials or ports. All approved names are visible to visitors. The service accepts up to 20 names including its own.
- **PUBLIC_ORIGIN** optionally specifies the exact HTTPS origin used by visitors, for example `https://diagnostics.example.org` after configuring that custom domain. Use a single canonical address. The origin must match the address in the browser. Add the custom hostname to `APPROVED_HOSTS` if it should also be a target.

Apply configuration changes by restarting or redeploying. With public checks off, the API rejects unapproved names before DNS and the interface starts in Demo if the approved list is empty.

## Request limits

The cloud API allows a single fixed HTTPS page per approved hostname on port 443 and a two- or five-second timeout per stage. The runner checks every resolved address and rejects a mixed result containing any restricted address. It connects only to checked addresses and does not follow redirects.

With public checks enabled, the server accepts a single ASCII or Punycode domain or its HTTPS root URL. It rejects IP literals, local suffixes, credentials, paths other than the root, queries, fragments and custom ports. It requests A and AAAA records from Google Public DNS over HTTPS. Incomplete, malformed or mixed restricted answers stop the check. The server selects a single validated address, preferring IPv4, then uses the original hostname for TLS verification and the HTTP Host header. It sends one HEAD request to `/` with no credentials. No additional connections are made to redirect destinations. Reports exclude raw addresses, response headers and bodies. Google receives the hostname. A blocked HEAD request does not establish an outage.

The service permits two simultaneous diagnostics, up to six runs per visitor IP and per hostname, and 15 runs total per rolling minute. Public availability requests additionally share a limit of three attempts per destination IP per minute across aliases. Shared networks may share the visitor limit. The server uses the nearest public forwarding hop on Render and the socket peer locally. Host and global limits are independent of forwarding headers. The limits are shared by all visitors to a single process. Keep this one-worker configuration unless replacing the in-memory limits and startup token with coordinated controls. A restart clears the counters and refreshes the token. Visitors with an old tab may need to refresh.

The token and origin check reduce cross-site submissions. They are not user authentication. The service is intended for a small portfolio deployment. For wider use, add edge traffic controls, shared limits and outbound network restrictions. Never configure sensitive internal services. The app has no report database. The hosting provider may retain HTTP request metadata.

## Release checks

- Open `/healthz` and confirm an HTTP 200 response with status `ok`.
- Test the project site and check that the result shows the complete project path. Only after validating the assigned service URL, [enable the link on GitHub Pages](../pages/README.md#link-the-python-service).
- From the public URL, confirm **Cloud server** appears. Open **Approved targets** and test the service hostname. Inspect the DNS, TCP, TLS and HTTP evidence. A cold start or policy error should be investigated before sharing the link.
- With public checks enabled, enter `example.com` and confirm **Live · Public HTTPS**. Verify the report only describes a single homepage check.
- Enter `localhost`. The app should reject the request without a network probe.
- Switch to Demo and choose **Expired certificate**. The report should show simulated evidence and a skipped HTTP check.
- Export the live report and demo report separately. Confirm the sources are `cloud` and `demo` respectively.
- Open a fresh tab and confirm History is empty. Check both a narrow screen and a desktop browser.

If the new release fails, suspend it or return to a known working deployment in Render. Review the application logs, approved targets and canonical origin before retrying. Keep any local test credentials and private reports out of the service.

## Developer test environment

On Linux or macOS, create an isolated environment at the project root.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-cloud.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/gunicorn cloud_app:app --bind 127.0.0.1:8000 --workers 1 --threads 6 --no-control-socket
```

Open `http://127.0.0.1:8000` to review the cloud interface. With no environment variables it opens Demo. Set `APPROVED_HOSTS` to a domain you control for a live check. For the standard desktop dashboard and offline exercises, follow [Windows setup](WINDOWS_SETUP.md).
