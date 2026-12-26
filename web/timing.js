/* Masarlens timing advisory. Synthetic, labelled examples only. The model
   accepts durations, never hostnames or history. No requests or persistence. */
(() => {
  "use strict";
  const four = ["dns", "tcp", "tls", "http"];
  const two = ["dns", "https"];
  const hints = {
    dns: ["DNS resolution", "Compare the DNS time on another run before investigating the website itself."],
    tcp: ["TCP connection", "Compare the connection time from another network you use."],
    tls: ["TLS setup", "Repeat the check and compare TLS setup time with TCP time."],
    http: ["HTTP response", "Compare response times across runs. A slow response alone cannot identify a server fault."],
    https: ["Browser HTTPS request", "Repeat the browser check. This timing may include connection setup."]
  };
  // K-nearest neighbours, k=3. Each row is one synthetic observation in ms.
  // Browser request time already includes any connection setup. Do not
  // count its nested TCP and TLS timings again or impute missing timings.
  const serverRows = {
    mixed: [[15,20,40,50],[80,65,130,170],[220,160,230,250],[390,350,510,600],[680,700,880,920],[1500,1300,1700,1500]],
    dns: [[600,25,40,50],[980,85,135,100],[1800,55,90,180],[2900,200,300,350]],
    tcp: [[25,580,45,80],[130,920,120,150],[45,1640,85,170],[130,2600,350,400]],
    tls: [[30,35,620,60],[100,130,940,190],[55,45,1600,130],[160,190,2700,375]],
    http: [[25,30,65,640],[90,80,160,980],[75,60,110,1730],[190,180,390,2800]]
  };
  const browserRows = {
    mixed: [[20,45],[110,180],[220,295],[510,640],[950,900],[1600,1950]],
    dns: [[650,40],[960,140],[1700,90],[2400,350]],
    https: [[35,620],[130,970],[75,1800],[260,2800]]
  };
  const transform = xs => xs.map(x => Math.log1p(x / 100));
  function fit(rows) {
    const samples = Object.entries(rows).flatMap(([label, examples]) =>
      examples.map(row => ({label, vector:transform(row)})));
    return xs => {
      const v = transform(xs);
      const nearest = samples.map(({label,vector}) => ({label, distance:
        vector.reduce((sum,x,i) => sum + (x-v[i])**2,0)}))
        .sort((a,b) => a.distance - b.distance).slice(0,3);
      return nearest.every(n => n.label === nearest[0].label) ? nearest[0].label : null;
    };
  }
  const server = fit(serverRows);
  const browser = fit(browserRows);
  globalThis.masarlensTiming = report => {
    if (report?.outcome !== "ok" || !Array.isArray(report.checks) ||
        !["cloud","browser","live"].includes(report.source)) return null;
    const viaBrowser = report.source === "browser";
    const names = viaBrowser ? two : four;
    const checks = names.map(name => report.checks.find(c => c.name === (name === "https" ? "http" : name)));
    if (checks.some(c => c?.status !== "pass" || !Number.isFinite(c.duration_ms) ||
        c.duration_ms < 0 || c.evidence?.source === "ip_literal")) return null;
    const status = checks.at(-1).evidence?.status_code;
    if (!(status >= 200 && status < 300)) return null;
    const xs = checks.map(c => c.duration_ms);
    const label = (viaBrowser ? browser : server)(xs);
    if (!label) return null;
    if (label === "mixed") return {label, summary:"No single stage stands out in this sample."};
    const i = names.indexOf(label);
    // Suppress weak or contradictory suggestions, even with unanimous votes.
    if (xs[i] < 500 || xs[i] < 1.8 * Math.max(...xs.filter((_,j) => j !== i))) return null;
    const [title,next] = hints[label];
    return {label, summary:title + " stands out at " + Math.round(xs[i]) + " ms.", next};
  };
})();
