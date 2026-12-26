/* Static Pages adapter. Targets for browser HTTPS probes come only from this map.
   Other public names are sent only to Google Public DNS, never fetched directly. */
window.pagesDiagnostics = (() => {
  "use strict";
  const site = new URL("./", location.href);
  const permitted = new Map([
    [site.hostname, site.href],
    ["api.github.com", "https://api.github.com/"],
  ]);
  const millis = start => Math.round((performance.now() - start) * 100) / 100;
  const check = (name, status, duration_ms, summary, evidence = {}, error = null) =>
    ({name, status, duration_ms, summary, evidence, error});
  const skipped = (name, why) => check(name, "skipped", 0, why);
  const finding = (stage, code, severity, title, message, next_step) =>
    ({code, severity, title, message, evidence_ids: [stage], next_step});

  function hostname(raw) {
    let name = raw.trim().toLowerCase();
    name = name.replace(/^https?:\/\//, "").replace(/\/$/, "").replace(/\.$/, "");
    const labels = name.split(".");
    if (name.length > 253 || labels.length < 2 ||
        !labels.every(x => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(x)) ||
        !/^[a-z]{2,63}$/.test(labels.at(-1)) ||
        /\.(local|internal|localhost|home|lan|test|invalid|arpa|onion|corp|example)$/.test(name)) {
      throw new Error("Enter a public DNS hostname only, without a port, path, IP address or login details.");
    }
    return name;
  }

  async function limited(seconds, action) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), seconds * 1000);
    try { return await action(controller.signal); }
    finally { clearTimeout(timer); }
  }

  const options = {credentials: "omit", cache: "no-store", redirect: "error", referrerPolicy: "no-referrer"};

  async function dnsLookup(host, seconds) {
    const start = performance.now();
    const replies = await Promise.all([1, 28].map(async type => {
      const family = type === 1 ? "IPv4" : "IPv6";
      try {
        const result = await limited(seconds, async signal => {
          const url = new URL("https://dns.google/resolve");
          url.searchParams.set("name", host);
          url.searchParams.set("type", String(type));
          const response = await fetch(url, {...options, signal});
          if (!response.ok) throw new Error("Resolver unavailable");
          return response.json();
        });
        if (!Number.isInteger(result.Status)) throw new Error("No DNS status");
        const answers = result.Status === 0 ? (result.Answer || [])
          .filter(a => a.type === type && typeof a.data === "string")
          .map(a => ({family, ip:a.data})) : [];
        return {family, status: result.Status, answers};
      } catch (error) {
        return {family, status: error.name === "AbortError" ? "timeout" : "unavailable", answers: []};
      }
    }));
    const addresses = replies.flatMap(r => r.answers);
    const evidence = {source:"Google Public DNS", addresses, results:replies.map(({family,status})=>({family,status}))};
    if (addresses.length) {
      return check("dns","pass",millis(start),"Public DNS returned addresses for this name.",evidence);
    }
    const missing = replies.every(r => r.status === 3);
    const empty = replies.every(r => r.status === 0);
    return check("dns","fail",millis(start),
      missing ? "The public resolver reported that the name does not exist." :
      empty ? "The resolver returned no A or AAAA records." : "The public lookup was inconclusive.",
      evidence, missing ? "name_not_found" : empty ? "no_address" : "lookup_unavailable");
  }

  async function webChecks(url, seconds) {
    const started = performance.now();
    const evidence = {method:"HEAD", url, redirects_followed:false, credentials:"omitted"};
    let http;
    try {
      const response = await limited(seconds, signal => fetch(url, {
        ...options, method:"HEAD", signal, redirect:"manual"
      }));
      http = response.type === "opaqueredirect" ?
        check("http","pass",millis(started),"Redirect received. The browser hid its status.",
          {...evidence, is_redirect:true}) :
        check("http","pass",millis(started),"The browser received HTTPS response headers.",
          {...evidence, status_code:response.status});
    } catch (error) {
      const timedOut = error.name === "AbortError";
      http = check("http","fail",millis(started),
        timedOut ? "The browser request timed out." : "The browser could not read a response.",
        evidence, timedOut ? "timeout" : "network_or_browser_policy");
    }
    const entry = performance.getEntriesByName(url, "resource")
      .filter(r => r.startTime >= started && r.initiatorType === "fetch").at(-1);
    const tcpDuration = entry && entry.secureConnectionStart - entry.connectStart;
    const tlsDuration = entry && entry.connectEnd - entry.secureConnectionStart;
    const protocol = entry?.nextHopProtocol;
    const handshake = http.status === "pass" && entry?.secureConnectionStart > 0;
    const tcp = handshake && /^(h2|http\/1\.[01])$/.test(protocol) && entry.connectStart > 0 && tcpDuration > 0 ?
      check("tcp","pass",+tcpDuration.toFixed(2),"Browser reported a new TCP connection.",
        {source:"Resource Timing", protocol, port:443}) :
      skipped("tcp", "No separate TCP timing. A connection may be reused or timing hidden.");
    const tls = handshake && tlsDuration > 0 ?
      check("tls","pass",+tlsDuration.toFixed(2),"Browser reported secure connection timing.",
        {source:"Resource Timing", protocol, certificate_details_available:false}) :
      skipped("tls","No separate TLS timing. The browser does not expose the certificate here.");
    return [tcp,tls,http];
  }

  function interpret(dns, http) {
    const findings = [];
    if (dns.status === "fail") {
      findings.push(finding("dns",dns.error,"warning","Check public DNS",dns.summary,
        dns.error === "lookup_unavailable" ?
        "Check whether your network permits Google Public DNS. This result alone cannot establish a website outage." :
        "Check the spelling and the domain’s public A and AAAA records."));
    } else if (http.status === "skipped") {
      findings.push(finding("dns","dns_only","info","Public DNS resolved",
        "The resolver returned an address. Website reachability is still unknown.",
        "Compare this answer with your local resolver. Use the Python edition for a full connection test on an authorized site."));
    }
    if (http.status === "fail") {
      findings.push(finding("http","browser_failure","warning","No readable response",http.summary,
        "Compare the page in a browser tab. Network conditions, certificate errors or browser policy can prevent this check."));
    }
    if (http.status === "pass") {
      const status = http.evidence.status_code;
      const redirected = http.evidence.is_redirect || (status >= 300 && status < 400);
      const ok = status >= 200 && status < 300;
      const title = redirected ? "Redirect received" : ok ? "HTTPS responded" : "HTTP status needs attention";
      const next = redirected ? "Review the destination separately. No redirect was followed." :
        ok ? "If the page still fails, compare the full page load. This request checked headers only." :
        status === 404 ? "Check the published project path and Pages configuration." :
        status === 429 ? "Wait for the request limit to reset before retrying." :
        "Check service status and access rules. Some services restrict HEAD requests.";
      findings.push(finding("http","browser_response",ok || redirected ? "info" : "warning",title,
        status ? "The browser received HTTP " + status + " over HTTPS." : http.summary,next));
    }
    return findings;
  }

  async function run(value, seconds) {
    const host = hostname(value);
    const url = permitted.get(host);
    const started = performance.now();
    const started_at = new Date().toISOString();
    // Browser HTTPS uses the browser resolver, independent of Google DNS.
    // Only the two fixed destinations in permitted can start a HEAD request.
    const [dns, later] = await Promise.all([
      dnsLookup(host, seconds),
      url ? webChecks(url, seconds) : ["tcp","tls","http"].map(
        name => skipped(name,"DNS-only target. No direct website request was made."))
    ]);
    const findings = interpret(dns,later[2]);
    return {source:"browser", started_at, duration_ms:millis(started),
      target:{host, url:url || host, query_redacted:false}, timeout_seconds_per_stage:seconds,
      outcome:findings.some(f=>f.severity==="warning")?"attention":"ok",
      checks:[dns,...later], findings,
      scope:url?"dns_and_browser_https":"public_dns_only",
      limitations:["Public DNS results may differ from the browser's resolver.",
        "HTTPS uses the browser's own connection. TCP and TLS timings may be unavailable.",
        "No independent certificate inspection, response body or redirect destination is tested."]};
  }

  return {run, hostname, targets:Array.from(permitted.keys()), siteHost:site.hostname};
})();
