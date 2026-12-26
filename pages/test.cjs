/* Development check. Run node pages/test.cjs after building, with jsdom 26 available. */
const { JSDOM } = require("jsdom");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const read = name => fs.readFileSync(path.join(__dirname, "../dist", name), "utf8");
const wait = () => new Promise(resolve => setImmediate(resolve));

async function test() {
  const origin = "https://portfolio.github.io/network/";
  const dom = new JSDOM(read("index.html"), {url: origin, runScripts:"outside-only"});
  const {window: w} = dom;
  const $ = id => w.document.getElementById(id);
  assert.equal(w.document.title, "Masarlens");
  assert.equal(w.document.querySelector(".brand").textContent.trim(), "Masarlens");
  const calls = [];
  w.ResizeObserver = class { observe() {} };
  w.HTMLDialogElement.prototype.close = function(){this.removeAttribute("open")};
  w.HTMLDialogElement.prototype.showModal = function(){this.setAttribute("open","")};
  w.performance.getEntriesByName = () => [];
  let status = 0;
  let download;
  w.URL.createObjectURL = blob => {
    download = new Promise(resolve => {
      const reader = new w.FileReader();
      reader.onload = () => resolve(JSON.parse(reader.result));
      reader.readAsText(blob);
    });
    return "blob:fixture";
  };
  w.URL.revokeObjectURL = () => {};
  w.HTMLAnchorElement.prototype.click = function(){ assert.match(this.download, /^Masarlens-diagnostic-.*\.json$/); };
  w.fetch = async (raw, opts={}) => {
    const url = new URL(raw, origin);
    calls.push(url.href);
    if (url.href === origin + "config.json") return new Response(read("config.json"));
    assert.equal(opts.credentials, "omit");
    if (url.hostname === "dns.google") {
      const type = Number(url.searchParams.get("type"));
      return Response.json({Status: status, Answer:[{type, data:type===1?"192.0.2.45":"2001:db8::2"}]});
    }
    assert.equal(opts.method, "HEAD");
    assert.equal(opts.redirect, "manual");
    assert.ok([origin, "https://api.github.com/"].includes(url.href));
    return new Response(null,{status:200});
  };
  for(const script of w.document.scripts) {
    assert.ok(script.src.startsWith(origin));
    w.eval(read(script.src.slice(origin.length)));
  }
  await wait();
  assert.equal($("connection-text").textContent, "Browser edition");
  const {cloudOrigin} = JSON.parse(read("config.json"));
  assert.equal($("switch-edition").hidden, !cloudOrigin);
  if (cloudOrigin) {
    assert.equal($("edition-link").href, cloudOrigin + "/");
    assert.equal($("edition-link").rel, "noreferrer");
    assert.equal($("edition-link").textContent, "Open full diagnostics");
  }
  assert.equal(calls.length, 1);
  $("demo").click();
  assert.equal($("scenario").options.length, 6);
  assert.equal(calls.length, 1);
  $("live").click();
  assert.equal($("target").value, "");
  assert.equal($("target").placeholder, "enter the link here");
  assert.equal($("target").validity.valueMissing, true);
  $("run").click();
  await wait();
  assert.equal(calls.length, 1);
  $("target").value = "portfolio.github.io";
  $("run").click();
  await wait();
  assert.equal($("source").textContent, "Live · Browser");
  assert.match($("advice").textContent,/HTTPS responded/);
  assert.equal(calls.length,4);
  $("export").click();
  const report = await download;
  assert.equal(report.source,"browser");
  assert.equal(report.checks[1].status,"skipped");
  assert.equal(report.checks[2].status,"skipped");
  $("target").value="example.org";
  $("run").click();
  await wait();
  assert.equal(calls.length,6);
  assert.equal($("source").textContent,"Live · DNS only");
  assert.match($("advice").textContent,/Public DNS resolved/);
  status = 3;
  $("run").click();
  await wait();
  assert.match($("advice").textContent,/Check public DNS/);
  for(const host of ["localhost","192.168.1.1","name.local","https://name.example.org/private?q=x","user:secret@host.org"]){
    $("target").value=host;
    $("run").click();
    await wait();
    assert.equal($("error").hidden,false);
  }
  assert.equal(calls.length,8);
  w.document.querySelector("[data-modal=history]").click();
  assert.equal($("history-options").children.length,3);
  $("history-options").lastChild.click();
  assert.equal($("target").value,"portfolio.github.io");
  $("expand").click();
  assert.equal(w.document.querySelectorAll("details[open]").length,4);
  $("clear").click();
  assert.equal($("target").value, "");
  assert.equal($("target").placeholder, "enter the link here");
  assert.equal($("export").hidden,true);
  status=0;
  w.performance.getEntriesByName = () => [{startTime:1000000,initiatorType:"fetch",
    connectStart:12,secureConnectionStart:24,connectEnd:42,nextHopProtocol:"h2"}];
  const measured = await w.pagesDiagnostics.run("api.github.com",5);
  assert.equal(measured.checks[1].duration_ms,12);
  assert.equal(measured.checks[2].duration_ms,18);
  w.fetch = async () => {throw new Error("Blocked")};
  const blocked = await w.pagesDiagnostics.run("api.github.com",5);
  assert.equal(blocked.outcome,"attention");
  assert.equal(blocked.checks[3].error,"network_or_browser_policy");
  await new Promise(resolve => setTimeout(resolve, 10));
  dom.window.close();
  console.log("Pages checks passed with deterministic browser and network fixtures.");
}
test().catch(error=>{console.error(error);process.exitCode=1});
