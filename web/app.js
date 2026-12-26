"use strict";

const $ = id => document.getElementById(id);
const paths = {
  history: "M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l3 2",
  book: "M12 6Q8 3 2 5v15q6-2 10 1 4-3 10-1V5Q16 3 12 6v15",
  pulse: "M2 12h5l3-9 4 18 3-9h5",
  layers: "m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5",
  globe: "M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20",
  timer: "M20 14a8 8 0 1 1-16 0 8 8 0 1 1 16 0M10 2h4M12 14l3-4M18 7l2-2",
  play: "M6 4.5Q6 3 7.5 4l12 7q1.5 1 0 2l-12 7Q6 21 6 19.5z",
  down: "m6 9 6 6 6-6", right: "m9 6 6 6-6 6", arrow: "M4 12h16m-7-7 7 7-7 7",
  flask: "M9 3h6M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M8 14h8",
  info: "M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M12 11v5M12 7.5v.1",
  download: "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
  shield: "M12 2l8 3v6q0 7-8 11-8-4-8-11V5zM8.5 12l2.5 2.5 4.5-5",
  x: "M6 6l12 12M6 18 18 6", check: "m5 12 4 4 10-10", minus: "M5 12h14",
  link: "M10 13a5 5 0 0 0 7 .2l3-3a5 5 0 0 0-7-7l-1.5 1.5M14 11a5 5 0 0 0-7-.2l-3 3a5 5 0 0 0 7 7l1.5-1.5",
  code: "m7 7-5 5 5 5m10-10 5 5-5 5m-4-13-2 16",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  list: "m3 6 1 1 2-3M10 6h11M3 12l1 1 2-3M10 12h11M3 18l1 1 2-3M10 18h11",
  spin: "M21 12a9 9 0 1 1-9-9",
};

function el(type, cls, ...children) {
  const node = document.createElement(type);
  node.className = cls;
  node.append(...children);
  return node;
}

function icon(name) {
  const box = el("i", name === "spin" ? "busy" : "");
  box.setAttribute("aria-hidden", "true");
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", paths[name]);
  svg.append(path);
  box.append(svg);
  return box;
}

for (const node of document.querySelectorAll("[data-icon]")) node.replaceWith(icon(node.dataset.icon));

// Decoration stays independent of the check runner. The CSS still frame also
// covers reduced motion, unsupported codecs and blocked autoplay.
function setupBackground() {
  const video = $("wave");
  if (!window.matchMedia || !video.canPlayType("video/mp4")) return;
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  function sync() {
    if (motion.matches || document.hidden) {
      video.pause();
      return;
    }
    video.muted = true;
    video.play()?.catch(() => { /* Keep the still frame. */ });
  }
  motion.addEventListener?.("change", sync);
  document.addEventListener("visibilitychange", sync);
  sync();
}
setupBackground();

const stages = {
  dns: ["globe", "DNS resolution", "Find IP addresses for the hostname",
    "The operating system resolves the name first. An IP address can be used directly."],
  tcp: ["link", "TCP connection", "Connect to the target port",
    "The first successful address is used again for the TLS and HTTP checks."],
  tls: ["shield", "TLS certificate", "Verify the certificate and hostname",
    "HTTPS requires a valid certificate chain and a matching hostname. HTTP skips this step."],
  http: ["code", "HTTP response", "Read the response status",
    "The check sends a GET and stops at the headers. A 404 or 503 is still an HTTP response."],
};
const labCases = [
  ["/", "Working service", "200", "pass"],
  ["/missing", "Missing page", "404", "warn"],
  ["/error", "Service unavailable", "503", "warn"],
  ["/redirect", "Redirect", "302", "info"],
  ["/slow", "Delayed response", "0.5s timeout", "warn"],
];
const titles = {
  dns_worker_error: "Resolver unavailable", dns_timeout: "Name lookup timed out",
  dns_resolution_failed: "Hostname lookup failed", tcp_refused: "Connection refused",
  tcp_timeout: "Connection timed out", tcp_connection_failed: "Couldn’t open a connection",
  tls_certificate_invalid: "Certificate verification failed", tls_timeout: "TLS timed out",
  tls_handshake_failed: "TLS handshake failed", http_tls_verification_failed: "Certificate check failed",
  http_timeout: "Response timed out", http_request_failed: "No valid HTTP response",
  http_success: "Service reachable", http_redirect: "Redirect received", http_not_found: "Page not found",
  http_access_denied: "Access denied", http_server_error: "Server error",
  http_client_error: "Request needs review", http_unexpected_status: "Unexpected response",
  insufficient_evidence: "Incomplete result",
};
const statusText = {
  200: "OK", 201: "Created", 204: "No content", 301: "Moved permanently", 302: "Found",
  304: "Not modified", 307: "Temporary redirect", 308: "Permanent redirect",
  400: "Bad request", 401: "Unauthorized", 403: "Forbidden", 404: "Not found",
  405: "Method not allowed", 429: "Too many requests", 500: "Internal server error",
  502: "Bad gateway", 503: "Service unavailable", 504: "Gateway timeout",
};
const tag = (type, ...parts) => el("span", "tag " + type, ...parts);
const labels = (title, description) => el("span", "labels",
  el("strong", "", title), el("small", "", description));
const when = report => new Date(report.started_at).toLocaleString(undefined,
  {month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit"});
const time = ms => ms >= 1000 ? (ms/1000).toFixed(2) + " s"
  : (ms < .01 ? "<0.01" : Number(ms.toFixed(ms < 1 ? 2 : 1))) + " ms";

let config;
const isCloud = () => config?.mode === "cloud";
const inBrowser = () => config?.mode === "browser";
const locationLabel = () => inBrowser() ? "Browser edition" : isCloud() ? "Cloud server" : "Running locally";

function targetOption(host) {
  const detail = inBrowser()
    ? (host === globalThis.pagesDiagnostics.siteHost ? "Check this dashboard" : "Check the GitHub API")
    : (config.urls?.[host] || "Test the home page");
  const button = el("button", "option", tag("pass", "HTTPS"), labels(host, detail), icon("globe"));
  button.onclick = () => {
    $("lab").close();
    $("target").value = host;
    $("form").requestSubmit();
  };
  return button;
}

function editionLink(url, title, note) {
  $("edition-link").href = url;
  $("edition-link").textContent = title;
  $("edition-info").textContent = note;
  $("switch-edition").hidden = false;
}

function configureDashboard() {
  $("guide-button").disabled = false;
  $("guide-footer").disabled = false;
  $("lab-button").hidden = false;
  if (inBrowser()) {
    const pages = globalThis.pagesDiagnostics;
    // Only navigate on click. Never forward input, report data or the dashboard token.
    if (/^https:\/\/[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\.onrender\.com$/.test(config.cloudOrigin || "")) {
      editionLink(config.cloudOrigin + "/", "Open full diagnostics",
        "Check DNS, TCP, TLS and HTTPS from a server. The first visit may take a minute.");
    }
    $("location").textContent = "Browser edition · Rule-based analysis";
    $("target-label").textContent = "Public hostname";
    $("target").maxLength = 265;
    $("approved-hosts").replaceChildren(...pages.targets.map(name=>new Option(name,name)));
    $("timeout").replaceChildren(new Option("2 sec","2"),new Option("5 sec","5"),new Option("10 sec","10"));
    $("timeout").value = "5";
    $("hint").textContent = "Hostnames go to Google Public DNS. HTTPS checks run only on the listed sites.";
    $("lab-button").replaceChildren(icon("globe"),"HTTPS targets");
    $("lab-title").textContent = "HTTPS targets";
    $("lab-intro").textContent = "Select a site to run a public DNS lookup and a browser HTTPS request. Other names get a DNS lookup only.";
    $("lab-options").replaceChildren(...pages.targets.map(targetOption));
    $("guide-intro").textContent = "Run checks directly in your browser. This dashboard and the GitHub API support HTTPS tests. Other public names receive DNS checks only.";
    $("guide-dns").textContent = "A and AAAA records come from Google Public DNS. Your network or browser might use a different resolver.";
    $("guide-tcp").textContent = "Browser timing is shown for a new TCP connection only when the timing and protocol are available. HTTP/3 uses a different transport.";
    $("guide-tls").textContent = "The browser enforces HTTPS trust and can report handshake timing. It does not expose the certificate chain or expiry here.";
    $("guide-http").textContent = "A HEAD request checks the current project page or GitHub API root. Redirects are not followed. A blocked browser request cannot prove that a site is down.";
    $("guide-sources").textContent = "Live results use your browser and the public resolver. Demo scenarios are fictional. Browser results stay in this tab unless exported.";
    $("guide-privacy").textContent = "Use public names only. Hostnames are sent to Google Public DNS. HTTPS targets receive a request with credentials omitted. History clears on refresh.";
    return;
  }
  if (!isCloud()) {
    $("location").textContent = "Local processing · Rule-based analysis";
    $("lab-options").replaceChildren(...labCases.map(item => labOption(item)));
    return;
  }
  $("location").textContent = "Cloud diagnostics · Rule-based analysis";
  editionLink("https://sarah24ah.github.io/ai-network-troubleshooter/", "Open browser checks",
    "Look up another public hostname or test from this browser.");
  $("target-label").textContent = "Approved hostname";
  $("target").maxLength = 300;
  $("timeout").replaceChildren(new Option("2 sec", "2"), new Option("5 sec", "5"));
  $("timeout").value = "5";
  $("hint").textContent = "Checks run from the cloud server. Choose an approved site to test its fixed HTTPS page.";
  $("approved-hosts").replaceChildren(...config.hosts.map(host => new Option(host, host)));
  $("lab-button").replaceChildren(icon("globe"), "Approved targets");
  $("lab-title").textContent = "Approved targets";
  $("lab-intro").textContent = config.hosts.length
    ? "Choose a hostname to test the listed HTTPS page from the cloud server."
    : "No targets are configured. Select Demo to explore example reports.";
  $("lab-options").replaceChildren(...config.hosts.map(targetOption));
  $("guide-intro").textContent = "Choose an approved hostname. The cloud server tests the listed page over HTTPS on port 443. Each stage has its own time limit.";
  $("guide-dns").textContent = "The cloud resolver looks up the hostname. A restricted address stops the test before a connection opens.";
  $("guide-sources").textContent = "Live cloud results measure the server’s connection. Your Wi-Fi, personal DNS settings and local firewall are outside this test. Demo reports use fictional data.";
  $("guide-privacy").textContent = "The server receives the approved hostname and timeout. The hosting provider may log request metadata. Report history stays in this tab until you refresh or clear it. Review addresses before sharing exports.";
  if (config.publicHttps) {
    $("target-label").textContent = "Public hostname";
    $("hint").textContent = "Enter a public domain for HTTPS checks. Public lookups use Google DNS.";
    $("lab-intro").textContent = config.hosts.length
      ? "Select a site for detailed diagnostics of its listed HTTPS page."
      : "Enter a public domain in Live test for a website availability check.";
    $("guide-intro").textContent = "Enter one public hostname, such as example.com. The cloud server checks the homepage over HTTPS on port 443. Approved targets have additional diagnostic details.";
    $("guide-dns").textContent = "Google Public DNS resolves new public names. Approved sites use the cloud resolver. Any restricted address stops the check.";
    $("guide-tcp").textContent = "Public checks connect to one validated address. Approved targets can try multiple addresses.";
    $("guide-http").textContent = "Public checks send one HEAD request to the homepage over the verified connection. Some websites block HEAD or automated traffic. Approved sites use a GET to the listed page. Redirects are never followed.";
    $("guide-privacy").textContent = "Use public names only. The server receives the hostname and timeout. Hosting providers may log traffic. History clears on refresh. Review exports before sharing.";
  } else if (!config.hosts.length) demo = true;
}

let demo = false, running = false, previous = false;
let liveReport = null, shown = null;
const historyItems = [];

function describe(c) {
  const e = c.evidence;
  if (c.status === "skipped") return c.summary;
  if (inBrowser() && !demo && c.name !== "dns" && !c.evidence.status_code) return c.summary;
  if (c.status === "fail") return e.verification_message || c.summary;
  switch (c.name) {
    case "dns":
      if (e.address_count != null) return c.summary;
      if (e.source === "ip_literal") return "IP supplied · No lookup needed";
      return e.addresses[0].ip + (e.addresses.length > 1 ? "  +" + (e.addresses.length - 1) + " more" : "");
    case "tcp": return e.connected ? c.summary : e.selected_address.ip + " · Port " + e.port;
    case "tls": return e.tls_version + " · Certificate verified";
    case "http": return "HTTP " + e.status_code + (statusText[e.status_code] ? " · " + statusText[e.status_code] : "");
  }
}

function stageTag(check) {
  if (!check) return tag("idle", running ? "Pending" : "Waiting");
  if (check.status === "skipped") return tag("skipped", icon("minus"), inBrowser() && !demo ? "Unmeasured" : "Skipped");
  if (check.status === "fail") return tag("fail", icon("x"), "Failed");
  if (check.evidence.source === "ip_literal") return tag("info", "IP literal");
  if (check.name === "http") {
    const code = check.evidence.status_code;
    if (code >= 400 || code < 200) return tag("warn", icon("info"), "Received");
    if (code >= 300) return tag("info", "Received");
  }
  return tag("pass", icon("check"), "Passed");
}

function extraChecks(c, report) {
  if (!report || c.status !== "pass") return [];
  const e = c.evidence;
  const notes = [];
  if (c.name === "dns" && e.source !== "ip_literal") {
    const counts = ["IPv4", "IPv6"].map(family => {
      const count = e[family.toLowerCase() + "_count"] ??
        e.addresses?.filter(a => a.family === family).length;
      const result = e.results?.find(item => item.family === family);
      if (result && result.status !== 0) return family + " unavailable";
      return Number.isInteger(count) ? family + " · " + count : null;
    });
    if (counts.every(Boolean)) notes.push("Addresses returned · " + counts.join(" / "));
  }
  if (c.name === "tls" && e.certificate_verified && e.certificate_not_after) {
    const remaining = Date.parse(e.certificate_not_after) - Date.parse(report.started_at);
    if (Number.isFinite(remaining) && remaining >= 0) {
      const days = Math.floor(remaining / 86400000);
      const period = days < 1 ? "less than one day" : days + (days === 1 ? " day" : " days");
      notes.push("Certificate lifetime at check time · " + period + " left." +
        (remaining <= 14 * 86400000 ? " Check the renewal schedule." : ""));
    }
  }
  if (c.name === "http" && report.timeout_seconds_per_stage > 0 && Number.isFinite(c.duration_ms)) {
    const used = c.duration_ms / (1000 * report.timeout_seconds_per_stage);
    notes.push("Response headers took " + time(c.duration_ms) + " of the " +
      report.timeout_seconds_per_stage + " s limit." +
      (used >= 0.8 ? " Close to the time limit. Repeat the check to compare." : " Page rendering was not measured."));
  }
  return notes;
}

function checkRow(name, c) {
  let [symbol, title, subtitle, help] = stages[name];
  if (isCloud() && config.publicHttps && !demo && (!shown || shown.scope === "public_https")) {
    help = $("guide-" + name).textContent;
  }
  if (inBrowser() && !demo) {
    const browserHelp = {
      dns:["Public DNS", "Look up IPv4 and IPv6 records","Answers come from Google Public DNS. A browser may resolve a different address."],
      tcp:["TCP timing","When a new TCP connection is visible","A separate connection timing requires a fresh connection and supported protocol."],
      tls:["TLS timing","When handshake timing is visible","The browser handles HTTPS trust. Certificate details are unavailable."],
      http:["HTTPS response","Check headers on approved sites","The browser requests headers only. It does not follow redirects."]
    };
    [title,subtitle,help] = browserHelp[name];
  }
  const row = el("summary", "", el("span", "tile " + name, icon(symbol)),
    labels(title, c ? describe(c) : subtitle));
  if (c && c.status !== "skipped") row.append(el("span", "duration", time(c.duration_ms)));
  row.append(stageTag(c), icon("down"));
  const detail = el("div", "detail", el("p", "", help));
  if (c && c.status !== "skipped") {
    if (c.summary !== describe(c)) detail.append(el("p", "", c.summary));
    for (const note of extraChecks(c, shown)) detail.append(el("p", "", note));
    if (c.error) detail.append(el("p", "", "Error code · " + c.error));
    detail.append(el("pre", "", JSON.stringify(c.evidence, null, 2)));
  }
  const item = el("details", "", row, detail);
  item.addEventListener("toggle", updateExpand);
  return item;
}

const rows = () => [...$("checks").children];
function updateExpand() {
  $("expand").textContent = rows().every(row => row.open) ? "Collapse all" : "Expand all";
}
$("expand").onclick = () => {
  const open = !rows().every(row => row.open);
  for (const row of rows()) row.open = open;
  updateExpand();
};

function labOption([path, title, code, tone], compact = false) {
  const button = el("button", "option", tag(tone, code),
    compact ? el("span", "labels", title) : labels(title, config.lab + path), icon("arrow"));
  button.onclick = () => {
    $("lab").close();
    $("target").value = config.lab + path;
    $("timeout").value = path === "/slow" ? "0.5" : "5";
    $("form").requestSubmit();
  };
  return button;
}

function renderAdvice(report) {
  const head = el("div", "panel-head row");
  const body = el("div", "advice-content");
  $("advice").replaceChildren(head, body);
  if (running) {
    head.append(el("h3", "", icon("spin"), "Running diagnostics"));
    body.append(el("p", "", inBrowser()
      ? "Waiting for public DNS and any supported HTTPS response from this browser."
      : "Waiting for evidence from " + (isCloud() ? "the hosting server" : "this computer") +
        ". Each stage gets up to " + $("timeout").value + " seconds. Dependent checks may be skipped."));
    return;
  }
  if (!report && inBrowser()) {
    head.append(el("h3", "", icon("globe"), "Live browser checks"));
    body.append(el("p", "", "Choose a site for DNS and HTTPS. Enter another public hostname above for a DNS lookup only."));
    for (const host of globalThis.pagesDiagnostics.targets) body.append(targetOption(host));
    const preview = el("button", "link", icon("layers"), "Explore demo cases");
    preview.onclick = () => $("demo").click();
    body.append(preview);
    return;
  }
  if (!report && isCloud()) {
    head.append(el("h3", "", icon("globe"), "Approved targets"));
    const tip = config.publicHttps
      ? (config.hosts.length ? "Choose a site below for detailed diagnostics." : "Enter a public domain to check availability.")
      : config.hosts.length
      ? "Select a site to run a live HTTPS check from the cloud server."
      : "Live tests need an approved hostname. Explore the six scenarios in Demo.";
    body.append(el("p", "", tip));
    for (const host of config.hosts.slice(0, 3)) body.append(targetOption(host));
    const preview = el("button", "link", icon("layers"), "Explore demo cases");
    preview.onclick = () => $("demo").click();
    body.append(preview);
    return;
  }
  if (!report) {
    head.append(el("h3", "", icon("flask"), "Local test lab"));
    body.append(el("p", "", "Try a real check against the built-in server on this computer. Choose a case to run it."));
    for (const item of labCases.slice(0, 3)) body.append(labOption(item, true));
    const more = el("button", "link", "All lab cases", icon("right"));
    more.onclick = () => $("lab").showModal();
    body.append(more);
    return;
  }

  const finding = report.findings[0];
  const http = report.checks.find(c => c.name === "http");
  const code = http.evidence.status_code;
  const ok = report.outcome === "ok";
  const error = finding.severity === "error";
  head.append(el("h3", "", icon("search"), "Diagnosis"),
    tag(ok ? "pass" : error ? "fail" : "warn", ok ? (report.scope === "public_dns_only" ? "Resolved" : "Reachable") : "Needs attention"));
  const title = finding.title || (code === 503 ? "Service unavailable" : titles[finding.code] || "Review the evidence");
  body.append(el("h4", "", title), el("p", "", finding.message));
  // Display estimates separately. Neither the report nor its export is modified.
  const estimate = globalThis.masarlensTiming?.(report);
  if (estimate) body.append(el("p", "timing-note", "ML timing estimate · " + estimate.summary));
  const steps = el("ol", "steps");
  if (report.source === "local_lab") {
    const labNote = {
      http_success: "Try the missing page in Local lab and compare the HTTP results.",
      http_not_found: "The lab deliberately returns 404 here. Run the working service to compare paths.",
      http_server_error: "The lab deliberately returns 503 here. Compare it with the working service on the same port.",
      http_redirect: "The lab redirects to /. Run the working service to check that destination.",
      http_timeout: "For /slow, set the timeout to 5 seconds and run again. The lab delays headers for 2 seconds.",
    };
    const isSlow = new URL(report.target.url).pathname === "/slow";
    if (labNote[finding.code] && (finding.code !== "http_timeout" || isSlow)) {
      steps.append(el("li", "", labNote[finding.code]));
    }
  }
  for (const f of report.findings) steps.append(el("li", "", f.next_step));
  if (estimate?.next) steps.append(el("li", "", estimate.next));
  if (steps.children.length === 1) {
    const check = finding.evidence_ids[0];
    let next = "Repeat the check after any change and compare both results in History.";
    if (ok) next = "Check the same URL again when symptoms recur and compare the two results in History.";
    if (error) next = "Expand " + stages[check][1] + " to review the error before you retest.";
    if (report.scope === "public_dns_only") next = "Choose an HTTPS target to compare a public DNS answer with a browser response.";
    if (demo) next = inBrowser() ? "Switch to Live test to run public DNS or a supported HTTPS check." : isCloud()
      ? "Choose another demo or switch to Live test for a cloud measurement."
      : "Switch to Live test to check an authorized service from this computer.";
    steps.append(el("li", "", next));
  }
  body.append(el("h3", "next", icon("list"), "Recommended steps"), steps);
}

function render() {
  const r = demo ? config.demos[Number($("scenario").value)] : liveReport;
  shown = r;
  $("form").hidden = demo;
  $("samples").hidden = !demo;
  $("live").setAttribute("aria-pressed", String(!demo));
  $("demo").setAttribute("aria-pressed", String(demo));
  for (const id of ["target", "timeout", "run", "live", "demo"]) $(id).disabled = running;
  if (isCloud() && !config.hosts.length && !config.publicHttps) $("run").disabled = true;
  for (const button of document.querySelectorAll('[data-modal="lab"], [data-modal="history"]')) {
    button.disabled = running;
  }
  $("run").replaceChildren(icon(running ? "spin" : "play"), running ? "Running…" : "Run diagnostics");
  $("export").hidden = !r;
  $("results-title").textContent = r ? r.target.host : "Diagnostic results";
  const source = !r ? (running ? "Running" : "Ready") : demo ? "Demo data"
    : r.scope === "public_https" ? (previous ? "Previous" : "Live") + " · Public HTTPS"
    : (previous ? "Previous" : "Live") + (r.source === "local_lab" ? " · Local lab" : r.source === "cloud" ? " · Cloud server" : r.source === "browser" ? (r.scope === "public_dns_only" ? " · DNS only" : " · Browser") : " result");
  $("source").textContent = source;
  $("source").className = "tag " + (demo ? "warn" : !r ? "idle" : previous ? "info" : "pass");
  $("metadata").hidden = !r;
  $("metadata").textContent = r ? [r.target.url, demo ? "Simulated" : when(r),
    time(r.duration_ms) + " total"].join("  ·  ") : "";
  $("checks").replaceChildren(...Object.keys(stages).map(name =>
    checkRow(name, r?.checks.find(c => c.name === name))));
  updateExpand();
  renderAdvice(r);
  $("announce").textContent = r ? source + ". " + r.findings[0].message : source;
}

function showError(message = "") {
  $("error").hidden = !message;
  $("error").textContent = message;
}

function markPrevious() {
  if (liveReport && !previous) {
    previous = true;
    render();
  }
}
$("target").oninput = () => { showError(); markPrevious(); };
$("timeout").onchange = markPrevious;

function cloudHostname(value) {
  const match = /^(?:https:\/\/)?([a-z0-9.-]+)(?::443)?\/?$/i.exec(value);
  if (!match) return "";
  const name = match[1].toLowerCase();
  if (config.hosts.includes(name)) return name;
  if (!config.publicHttps || name.length > 253) return "";
  const labels = name.split(".");
  const suffix = labels.at(-1);
  if (labels.length < 2 || !/^(?:[a-z]{2,63}|xn--[a-z0-9-]+)$/.test(suffix) ||
      /^(arpa|corp|example|home|internal|intranet|invalid|lan|local|localdomain|localhost|onion|private|test)$/.test(suffix)) return "";
  return labels.every(s => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(s)) ? name : "";
}

$("form").onsubmit = async event => {
  event.preventDefault();
  if (running || demo || !config) return;
  let target = $("target").value.trim();
  const timeout = Number($("timeout").value);
  if (!target) return showError("Enter one hostname or URL to start.");
  if (isCloud()) {
    // Avoid sending an accidentally pasted private name, path or credential to the host.
    target = cloudHostname(target);
    if (!target) {
      markPrevious();
      if (config.publicHttps) return showError("Enter a public hostname such as example.com. Leave out IP addresses, paths, credentials and custom ports.");
      return showError("Choose an approved hostname. Other names, paths and credentials stay in this browser.");
    }
  }
  liveReport = null;
  previous = false;
  running = true;
  showError();
  render();
  try {
    let result;
    if (inBrowser()) {
      const host = globalThis.pagesDiagnostics.hostname(target);
      result = await globalThis.pagesDiagnostics.run(host,timeout);
    } else {
      const response = await fetch("/api/run", {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-Dashboard-Token": config.token},
        body: JSON.stringify({target, timeout}),
      });
      if (response.status === 429) {
        const seconds = Number(response.headers.get("Retry-After"));
        return showError(seconds > 0 && seconds <= 120
          ? "The service is busy. Try again in " + seconds + " seconds."
          : "The service is busy. Try again shortly.");
      }
      if (response.status === 403 && !response.headers.get("Content-Type")?.includes("application/json")) {
        return showError("The request was declined. Refresh the dashboard and try again.");
      }
      result = await response.json();
      if (response.ok && isCloud() && result.source !== "cloud") {
        return showError("The server returned an unexpected report. Refresh and retry.");
      }
      if (!response.ok) return showError(result.error || "The test could not start.");
    }
    if (!Array.isArray(result?.checks) || !Array.isArray(result.findings) || !result.findings.length ||
        !result.target?.host || !Object.keys(stages).every(name => result.checks.some(c => c?.name === name && c.evidence))) {
      return showError("The result was incomplete. Refresh the dashboard and try again.");
    }
    liveReport = result;
    historyItems.unshift(result);
    historyItems.length = Math.min(historyItems.length, 10);
    $("connection-text").textContent = locationLabel();
    $("connection").classList.add("connected");
  } catch (error) {
    if (inBrowser()) return showError(error.message || "The browser check could not finish.");
    $("connection-text").textContent = "Disconnected";
    $("connection").classList.remove("connected");
    showError(isCloud() ? "The cloud service did not respond. Refresh this page and try again."
      : "Lost the dashboard connection. Start the Python app and open the address in its terminal.");
  } finally {
    running = false;
    render();
    $("run").focus({preventScroll: true});
  }
};

$("export").onclick = () => {
  if (!shown) return;
  const file = new Blob([JSON.stringify(shown, null, 2) + "\n"], {type: "application/json"});
  const url = URL.createObjectURL(file);
  const link = el("a", "");
  link.href = url;
  const stamp = (shown.started_at || new Date().toISOString()).slice(0, 19).replaceAll(":", "-");
  link.download = "Masarlens-diagnostic-" + shown.source + "-" + stamp + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

function showHistory() {
  const list = $("history-options");
  list.replaceChildren();
  $("clear").hidden = historyItems.length === 0;
  if (!historyItems.length) list.append(el("p", "", "No live tests in this tab yet."));
  for (const item of historyItems) {
    const ok = item.outcome === "ok";
    const label = item.source === "local_lab" ? "Local lab" : item.source === "cloud" ? "Cloud" : item.source === "browser" ? "Browser" : "Live";
    const code = item.checks[3].evidence.status_code;
    const outcome = code ? "HTTP " + code : item.findings[0].title || titles[item.findings[0].code];
    const button = el("button", "option", tag(ok ? "pass" : "warn", ok ? "OK" : "Review"),
      labels(item.target.url, label + " · " + outcome + " · " + when(item)), icon("right"));
    button.onclick = () => {
      $("history").close();
      previous = true;
      demo = false;
      liveReport = item;
      // Never reconstruct a request from a query-redacted report.
      $("target").value = ["browser", "cloud"].includes(item.source) ? item.target.host : item.target.query_redacted ? "" : item.target.url;
      $("timeout").value = String(item.timeout_seconds_per_stage);
      showError();
      render();
    };
    list.append(button);
  }
}

$("clear").onclick = () => {
  historyItems.length = 0;
  liveReport = null;
  $("target").value = "";
  previous = false;
  showHistory();
  render();
};
for (const button of document.querySelectorAll("[data-modal]")) {
  button.onclick = () => {
    if (button.dataset.modal === "history") showHistory();
    $(button.dataset.modal).showModal();
  };
}
for (const button of document.querySelectorAll(".close")) {
  button.onclick = () => button.closest("dialog").close();
}
$("demo").onclick = () => { demo = true; showError(); render(); };
$("live").onclick = () => { demo = false; showError(); render(); };
$("scenario").onchange = render;

async function start() {
  try {
    const response = await fetch(globalThis.pagesDiagnostics ? "./config.json" : "/api/config");
    if (!response.ok) throw new Error();
    config = await response.json();
    config.demos.forEach((sample, index) => $("scenario").add(new Option(sample.scenario, index)));
    configureDashboard();
    $("connection-text").textContent = locationLabel();
    $("connection").classList.add("connected");
    render();
  } catch {
    $("connection-text").textContent = "Unavailable";
    showError("The dashboard is unavailable. Refresh this page or check the server address.");
  }
}
start();
