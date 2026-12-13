/* Windows Edge browser check. Starts a fresh loopback server and temporary profile. */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtemp, readFile, realpath, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, dirname, join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";

const complete = process.argv.includes("--complete");
const root = await mkdtemp(join(tmpdir(), "qraftnet-e2e-"));
const server = spawn(".venv/Scripts/python.exe",
  ["-B", "scripts/launch_qraftnet.py", "--no-browser", "--port", "0", "--camera-python", join(root, "missing.exe")], { windowsHide: true });
let browser, ws;
const serverOutput = [];
server.stdout.on("data", buffer => serverOutput.push(buffer.toString()));
server.stderr.on("data", buffer => process.stderr.write(buffer));

async function until(task, seconds = 12) {
  const end = Date.now() + seconds * 1000;
  while (Date.now() < end) {
    const result = await task();
    if (result) return result;
    await delay(125);
  }
  throw new Error("Timed out waiting for browser state.");
}

try {
  const url = await until(() => serverOutput.join("").match(/http:\/\/127\.0\.0\.1:\d+/)?.[0]);
  const response = await fetch(url);
  assert.equal(response.status, 200);
  assert.match(await response.text(), /Attention session lab/);
  const denied = await fetch(url + "/api/start", { method: "POST",
    headers: { Origin: "http://other.invalid", "Content-Type": "application/json" }, body: "{}" });
  assert.equal(denied.status, 403);
  const edge = process.env.QRAFT_EDGE ?? "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
  browser = spawn(edge, ["--headless=new", "--no-proxy-server", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
    "--window-size=1500,1050", "--remote-debugging-port=0", `--user-data-dir=${root}`, "about:blank"],
    { stdio: "ignore", windowsHide: true });
  const port = await until(async () => {
    try { return (await readFile(join(root, "DevToolsActivePort"), "utf8")).split(/\r?\n/)[0]; }
    catch { return null; }
  });
  const target = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(url)}`, { method: "PUT" });
  assert.equal(target.status, 200);
  const page = await target.json();
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener("open", resolve, { once: true });
    ws.addEventListener("error", reject, { once: true });
  });
  let id = 0;
  const pending = new Map(), exceptions = [];
  ws.addEventListener("message", event => {
    const message = JSON.parse(event.data);
    if (message.method === "Runtime.exceptionThrown") exceptions.push(message.params.exceptionDetails.text);
    if (pending.has(message.id)) {
      const { resolve, reject } = pending.get(message.id); pending.delete(message.id);
      if (message.error) reject(new Error(message.error.message)); else resolve(message.result);
    }
  });
  function rpc(method, params = {}) {
    return new Promise((resolve, reject) => {
      const current = ++id;
      const timeout = setTimeout(() => {
        pending.delete(current);
        reject(new Error(`CDP method timed out: ${method}`));
      }, 12000);
      pending.set(current, {
        resolve: value => { clearTimeout(timeout); resolve(value); },
        reject: error => { clearTimeout(timeout); reject(error); },
      });
      ws.send(JSON.stringify({ id: current, method, params }));
    });
  }
  const evaluate = async expression => {
    const out = await rpc("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (out.exceptionDetails) throw new Error(out.exceptionDetails.exception?.description ?? "Browser evaluation error");
    return out.result.value;
  };
  await rpc("Runtime.enable");
  await rpc("Page.enable");

  await rpc("Page.setDownloadBehavior", { behavior: "allow", downloadPath: root });
  try { await until(() => evaluate("Boolean(document.querySelector('#start')?.onclick)")); }
  catch (error) {
    console.error(await evaluate("JSON.stringify({source:location.href,title:document.title,text:document.body?.innerText.slice(0,240),resources:performance.getEntriesByType('resource').map(r=>[r.name,r.responseStatus])})"), exceptions);
    throw error;
  }
  await evaluate("document.querySelector('#faults').checked=true; document.querySelector('#start').click()");
  await until(() => evaluate("Boolean(document.querySelector('#game').contentDocument?.querySelector('#launch')?.onclick)"));
  await evaluate("document.querySelector('#camera').click()");
  await until(() => evaluate("document.querySelector('#camera-state').textContent === 'camera runtime unavailable'"));
  await evaluate(`(() => {
    const doc=document.querySelector('#game').contentDocument;
    const next=()=>doc.querySelector('#next').click();
    doc.querySelector('#launch').click();
    doc.querySelector('[data-item=training-target]').click(); next();
    doc.querySelectorAll('button[aria-label="2 antennae, striped belly"]').forEach(button=>button.click());
    next(); next(); next();
  })()`);
  await until(() => evaluate("document.querySelector('#game-status').textContent === 'Recording scored play'"));
  await evaluate(`document.querySelector('#game').contentDocument.querySelector('button[aria-label="2 antennae, striped belly"]').click()`);
  await until(() => evaluate("document.querySelectorAll('#windows tr td').length >= 14"), 26);
  const canvasFilled = await evaluate(`(() => {
    const canvas=document.querySelector('#eeg');
    let count=0; const data=canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data;
    for(let i=0;i<data.length;i+=4) if(data[i]===127 && data[i+1]===239) count++;
    return count>0;
  })()`);
  // A fault-injection preview may have gaps, but the nominal window must leave visible trace/trend marks.
  const trendFilled = await evaluate("document.querySelector('#trends').getContext('2d').getImageData(0,0,1000,150).data.some((value, i) => i % 4 === 3 && value > 0)");
  assert.ok(canvasFilled || trendFilled);
  if (complete) await until(() => evaluate("document.querySelector('#game-status').textContent === 'completed'"), 40);
  await evaluate("document.querySelector('#end').click()");
  await until(() => evaluate("!document.querySelector('#download').disabled"));
  await evaluate("document.querySelector('#download').click()");
  const report = await until(async () => {
    try { return JSON.parse(await readFile(join(root, "qraftnet-session-report.json"), "utf8")); }
    catch { return null; }
  });
  assert.equal(report.ended, true);
  assert.equal(report.game.score.hits, 1);
  assert.equal(report.game.score.status, complete ? "completed" : "interrupted");
  assert.equal(report.game.score.omissions, complete ? 5 : null);
  assert.equal(report.game.model_status, "withheld_incompatible_balladeer_features");
  assert.equal(report.game.actions, 1);
  assert.equal(report.virtual_eeg.origin, "synthetic_digital_twin");
  assert.ok(report.windows.length >= 2);
  assert.ok(report.windows[1].virtual_eeg.packet_loss_fraction > 0);
  assert.equal(report.windows[0].camera.facing_fraction, null);
  assert.equal(report.combined_attention, null);
  assert.deepEqual(exceptions, []);
  console.log("Edge end-to-end passed (" + report.game.score.status + "): game, shared clock, virtual faults, timeline, withholding and report download.");
} finally {
  ws?.close();
  browser?.kill();
  server.kill();
  const cleanup = await realpath(root);
  if (dirname(cleanup) === await realpath(tmpdir()) && basename(cleanup).startsWith("qraftnet-e2e-")) {
    await rm(cleanup, { recursive: true, force: true, maxRetries: 10, retryDelay: 300 }).catch(() => {});
  }
}
