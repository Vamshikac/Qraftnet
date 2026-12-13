const get = id => document.getElementById(id);
const game = get("game");
let token, clock, report, timer, cameraEnabled = false, chain = Promise.resolve(), active = false;
let acknowledgeScore;
const instant = () => performance.timeOrigin + performance.now();
const text = (id, value) => { get(id).textContent = value; };
const pct = n => n == null ? "—" : (100 * n).toFixed(0) + "%";

async function post(route, data = {}) {
  const response = await fetch("/api/" + route, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, ...data }),
  });
  if (!response.ok) throw Error("The session could not accept the request.");
  return response.json();
}

async function syncClock() {
  let best;
  for (let i = 0; i < 5; i++) {
    const a = instant();
    const response = await fetch("/api/clock", { cache: "no-store" });
    const { clock_ms } = await response.json();
    const b = instant();
    const candidate = { offset: clock_ms - (a + b) / 2, uncertainty_ms: (b - a) / 2 };
    if (!best || candidate.uncertainty_ms < best.uncertainty_ms) best = candidate;
  }
  if (best.uncertainty_ms > 100) throw Error("Clock alignment could not be established.");
  return best;
}

window.addEventListener("message", event => {
  if (!active || event.origin !== location.origin || event.source !== game.contentWindow
      || event.data?.source !== "astro-rescue-bridge-v1") return;
  const { run, kind, instant: t, score } = event.data;
  chain = chain.then(() => post("event", {
    kind, run, score, clock_ms: t + clock.offset, uncertainty_ms: clock.uncertainty_ms,
  })).then(() => {
    if (kind === "score") acknowledgeScore?.();
  }).catch(error => { text("activity", error.message + " Check the game connection."); });
});

function drawTrace(values) {
  const canvas = get("eeg"), ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  ctx.clearRect(0, 0, width, height);
  ctx.strokeStyle = "#29414d";
  ctx.beginPath();
  for (let i = 1; i < 8; i++) { ctx.moveTo(width * i / 8, 0); ctx.lineTo(width * i / 8, height); }
  ctx.moveTo(0, height / 2); ctx.lineTo(width, height / 2); ctx.stroke();
  if (!values?.length) return;
  ctx.strokeStyle = "#7fefd0";
  ctx.lineWidth = 2;
  ctx.beginPath();
  let continuing = false;
  values.forEach((value, i) => {
    if (value === null) { continuing = false; return; }
    const x = i * width / (values.length - 1), y = height / 2 - value * height / 90;
    if (continuing) ctx.lineTo(x, y); else ctx.moveTo(x, y);
    continuing = true;
  });
  ctx.stroke();
}

function drawTrends(windows) {
  const canvas = get("trends"), ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  ctx.clearRect(0, 0, width, height);
  for (const [series, color] of [[windows.map(row => row.camera.coverage), "#7fefd0"],
                                [windows.map(row => row.virtual_eeg.usable_fraction), "#ffe29c"]]) {
    ctx.strokeStyle = ctx.fillStyle = color; ctx.lineWidth = 2;
    ctx.beginPath();
    const points = series.map((value, i) => [22 + i * (width - 44) / Math.max(4, series.length - 1),
                                              height - 12 - value * (height - 24)]);
    points.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
    ctx.stroke();
    points.forEach(([x, y]) => { ctx.beginPath(); ctx.arc(x, y, 4, 0, 2 * Math.PI); ctx.fill(); });
  }
}

function render(data) {
  const gameScore = data.game.score;
  text("game-status", gameScore ? gameScore.status : data.block_started ? "Recording scored play" : "Waiting for scored play");
  text("game-score", gameScore
    ? `Correct picks ${gameScore.hits} · Other picks ${gameScore.commissions} · Missed targets ${gameScore.omissions ?? "—"}. BALLADEER inference withheld for this game.`
    : `Recorded game actions ${data.game.actions}. BALLADEER inference withheld for this game.`);
  text("camera-state", data.camera_status.replaceAll("_", " "));
  const camera = data.webcam;
  const degrees = value => value == null ? "—" : value.toFixed(1) + "°";
  text("yaw", degrees(camera?.yaw)); text("pitch", degrees(camera?.pitch));
  const blinkRows = data.windows.filter(row => row.camera.coverage > 0);
  text("blinks", blinkRows.length ? blinkRows.reduce((sum, row) => sum + row.camera.blink_events, 0) : "—");
  text("away", camera?.valid ? (camera.away ? "Sustained head turn" : "No sustained head turn") : "Head orientation unavailable.");
  const eeg = data.virtual_eeg.latest;
  drawTrace(data.virtual_eeg.preview_uv?.length > 1 ? data.virtual_eeg.preview_uv : eeg?.trace_uv);
  drawTrends(data.windows);
  text("eeg-state", eeg ? `Fp1 (µV) · ${eeg.scenario.replaceAll("_", " ")} · ${pct(eeg.usable_fraction)} usable · ${pct(eeg.packet_loss_fraction)} packet loss.`
    : "Live synthetic preview during scored play. Quality updates every eight seconds.");
  if (data.windows.length) {
    get("windows").replaceChildren(...data.windows.map(row => {
      const tr = document.createElement("tr");
      for (const value of [`${(row.start_ms / 1000).toFixed(1)}–${(row.end_ms / 1000).toFixed(1)} s`,
        row.game_actions, row.analysis.linked_game_and_pose?.actions_with_pose_observation ?? "—",
        pct(row.camera.coverage), pct(row.camera.facing_fraction),
        pct(row.virtual_eeg.usable_fraction), pct(row.virtual_eeg.alpha_relative_power)]) {
        const td = document.createElement("td"); td.textContent = value; tr.append(td);
      }
      return tr;
    }));
  }
  text("join-status", "Synchronized descriptive observations. A combined attention score is withheld because the streams lack a validated shared endpoint.");
  get("download").disabled = !data.ended;
}

async function poll() {
  const current = token;
  try {
    const response = await fetch("/api/status?token=" + encodeURIComponent(current));
    if (!response.ok) throw Error();
    const next = await response.json();
    if (current !== token) return;
    report = next;
    render(report);
  } catch {
    if (current === token) text("activity", "Session connection unavailable.");
  }
}

get("start").onclick = async () => {
  get("start").disabled = true;
  try {
    clock = await syncClock();
    token = (await post("start", { faults: get("faults").checked })).token;
    active = true; report = null; cameraEnabled = false;
    get("camera").textContent = "Enable webcam";
    game.src = "/task/?integrated";
    game.hidden = false; get("game-placeholder").hidden = true;
    get("windows").innerHTML = '<tr><td colspan="7">No complete windows</td></tr>';
    get("camera").disabled = get("end").disabled = false;
    get("download").disabled = true;
    text("activity", `Session active. Clock uncertainty ≤ ${clock.uncertainty_ms.toFixed(1)} ms at start. Webcam is optional.`);
    await poll(); timer = setInterval(poll, 800);
  } catch (error) {
    text("activity", error.message);
    get("start").disabled = false;
  }
};

get("camera").onclick = async () => {
  const button = get("camera");
  button.disabled = true;
  try {
    await post("camera", { enabled: !cameraEnabled });
    cameraEnabled = !cameraEnabled;
    button.textContent = cameraEnabled ? "Disable webcam" : "Enable webcam";
    await poll();
  } catch (error) { text("activity", error.message); }
  finally { button.disabled = !active; }
};

get("end").onclick = async () => {
  get("end").disabled = true;
  try {
    const stop = game.contentDocument?.getElementById("stop");
    if (stop && !stop.hidden) {
      const delivered = new Promise(resolve => { acknowledgeScore = resolve; });
      stop.click();
      await Promise.race([delivered, new Promise(resolve => setTimeout(resolve, 1400))]);
      acknowledgeScore = null;
    }
    await chain;
    await post("end");
    active = false;
    clearInterval(timer);
    get("camera").disabled = true;
    get("start").disabled = false;
    game.hidden = true; game.removeAttribute("src");
    get("game-placeholder").hidden = false;
    text("game-placeholder", "Session finished. The scored export is available in the session report.");
    text("activity", "Session finished. Download the report to save these local observations.");
    await poll();
  } catch (error) {
    text("activity", error.message);
    get("end").disabled = false;
  }
};

get("download").onclick = () => {
  if (!report?.ended) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: "qraftnet-session-report.json" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
window.addEventListener("pagehide", () => {
  if (active && token) navigator.sendBeacon("/api/end", new Blob([JSON.stringify({token})],
    { type: "application/json" }));
});
drawTrace();
