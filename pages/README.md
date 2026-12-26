# Masarlens for GitHub Pages

The public dashboard runs in a browser. It does not run Flask, request login credentials or send anything on page load beyond fetching its own static assets.

- **Live test** sends a public hostname to Google Public DNS for A and AAAA records. Use only public DNS names. The system resolver can return different results.
- **HTTPS targets** checks the current project URL or the GitHub API root with a browser HEAD request. The browser selects its own route. The addresses in the DNS results are not forced on the connection.
- **TCP and TLS** durations use browser resource timings when exposed. A reused connection, a different transport or missing timing data leaves the stage unmeasured. The browser edition cannot inspect certificate details.
- **Demo** uses six synthetic reports generated from the Python rule engine. History and exports preserve the source of live results. No API key or cloud backend is required.

Use the desktop app for direct checks on a computer or the Flask app for approved server-side measurements.

A clean load shows the placeholder `enter the link here`. Selecting a listed target still submits the selected name. The DNS and supported HTTPS requests run concurrently. Only successful measurements with enough evidence get a local ML timing estimate. The browser cannot read certificate expiry.

## Development

From the project root run the following commands. Node and jsdom are only needed for the optional interaction tests.

```sh
python3 pages/build.py
npm install --no-save --no-package-lock --ignore-scripts jsdom@26
node pages/test.cjs
node --test pages/test-insights.cjs
```

Publish only the eleven files inside the generated `dist/` directory to the root of the `gh-pages` branch. In GitHub Pages settings choose **Deploy from a branch**, then **gh-pages** and **/ (root)**. The static dashboard uses relative paths so it can be hosted under the project URL.

## Link the Python service

After verifying your own Render deployment, build with `python3 pages/build.py --cloud-origin https://YOUR-SERVICE.onrender.com`, replacing the example with the exact lowercase HTTPS origin assigned by Render. Rerun the interaction tests and publish the generated files. **Open full diagnostics** navigates to the hosted dashboard. Its API stays on the same origin as the Python service. The link never passes the typed hostname, token or results, and page load does not wake the service.

Before retiring or renaming the service, rebuild without the option and republish to remove the link. Check the public page before releasing the hostname.
