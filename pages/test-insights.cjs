/* Run with node --test pages/test-insights.cjs. No third-party modules. */
"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");
require("../web/timing.js");
const estimate = globalThis.masarlensTiming;
function sample(times, source="cloud") {
  return {source, outcome:"ok",checks:["dns","tcp","tls","http"].map((name,i) => ({
    name, duration_ms: times[i], status: times[i] === null ? "skipped" : "pass",
    evidence:name === "http" ? {status_code:200} : {}
  }))};
}
// These timing vectors are separate from the labelled examples in timing.js.
for (const [label, times] of [
  ["dns",[1320,52,120,90]], ["tcp",[62,1320,100,90]],
  ["tls",[62,52,1300,110]], ["http",[62,52,110,1260]],
  ["mixed",[55,40,90,120]], ["mixed",[1050,900,1140,1020]]
]) {
  test("Server timing " + label + " " + times.join("/"), () => {
    const r = sample(times);
    const original = JSON.stringify(r);
    assert.equal(estimate(r)?.label, label);
    assert.equal(JSON.stringify(r),original);
  });
}
for (const [label,times] of [
  ["https",[80,null,null,1310]], ["dns",[1320,null,null,110]], ["mixed",[100,10,20,140]]
]) {
  test("Browser timing " + label, () => assert.equal(estimate(sample(times,"browser"))?.label,label));
}
test("No advice on incomplete, simulated or failed reports", () => {
  for (const source of ["demo","local_lab","preview"]) assert.equal(estimate(sample([52,61,89,1500],source)),null);
  for (const value of [NaN,-5,null,Infinity,undefined]) assert.equal(estimate(sample([52,value,89,1500])),null);
  assert.equal(estimate(sample([80,null,null,null],"browser")),null);
  const r=sample([80,45,170,1520]);
  r.checks[1].status="fail";
  assert.equal(estimate(r),null);
  r.checks[1].status="pass";
  for (const code of [301,403,503]) {
    r.checks[3].evidence.status_code=code;
    assert.equal(estimate(r),null);
  }
});
test("No cause inferred for overlapping stages or short samples", () => {
  for (const times of [[360,20,25,71],[30,40,990,1000],[170,170,180,210]]) {
    assert.equal(estimate(sample(times))?.next,undefined);
  }
});
