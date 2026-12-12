const get = id => document.getElementById(id);
const controls = get("controls");
const canvas = get("waveform");
const plot = canvas.getContext("2d");
const api = "/api/eeg/v1/";
const colors = ["#9cf0ca", "#85cdf3", "#d5bbff", "#f6c693"];
let current, polling = false, busy = false, revision = 0;

function draw(state) {
  const channels = state.source.channel_names;
  const samples = state.latest_samples;
  const width = canvas.clientWidth;
  const lane = 76;
  const height = lane * channels.length;
  const pixelRatio = window.devicePixelRatio || 1;
  canvas.style.height = `${height}px`;
  canvas.setAttribute("aria-label", `Simulated EEG waveforms for ${channels.join(", ")} at ${state.source.rate_hz} Hz`);
  canvas.width = width * pixelRatio;
  canvas.height = height * pixelRatio;
  plot.scale(pixelRatio, pixelRatio);
  const rate = state.source.rate_hz;
  const end = Math.max(rate * 2, state.session.scheduled_samples);
  const start = end - rate * 2;
  const left = Math.min(72, width / 4);
  let limit = 80;
  for (const sample of samples) {
    for (const value of sample.values_uv) if (value !== null) limit = Math.max(limit, Math.abs(value));
  }
  limit = Math.ceil(limit / 20) * 20;
  get("amplitude").textContent = `±${limit} µV per channel`;
  channels.forEach((name, channel) => {
    const mid = (channel + .5) * lane;
    plot.strokeStyle = "#2e424b";
    plot.beginPath();
    plot.moveTo(left, mid);
    plot.lineTo(width - 8, mid);
    plot.stroke();
    plot.fillStyle = colors[channel % colors.length];
    plot.font = "12px system-ui";
    plot.fillText(name, 10, mid + 4, left - 14);
    plot.strokeStyle = plot.fillStyle;
    plot.beginPath();
    let previous = null;
    for (const sample of samples) {
      const value = sample.values_uv[channel];
      if (value === null) {
        previous = null;
        continue;
      }
      const x = left + (sample.sequence - start) / (rate * 2) * (width - left - 8);
      const y = mid - (value / limit) * (lane / 2 - 6);
      if (previous === null || sample.sequence !== previous + 1) plot.moveTo(x, y);
      else plot.lineTo(x, y);
      previous = sample.sequence;
    }
    plot.stroke();
  });
}

function updateButtons() {
  const state = current?.connection;
  get("connect").disabled = busy || state !== "disconnected";
  get("start").disabled = busy || state !== "connected";
  get("stop").disabled = busy || state !== "streaming";
  get("disconnect").disabled = busy || !state || state === "disconnected";
}

function render(state) {
  current = state;
  const { connection, session, quality, features, availability } = state;
  const connectionText = connection[0].toUpperCase() + connection.slice(1);
  if (get("connection").textContent !== connectionText) get("connection").textContent = connectionText;
  get("rate").textContent = `${state.source.rate_hz} Hz · ${state.source.channel_names.length} channels`;
  get("signal").textContent = availability.live_signal ? "Receiving synthetic samples"
    : session.status === "running" ? "No recent signal"
    : session.id ? `Session ${session.status}.${state.latest_samples.length ? " Showing recent acquisition history." : ""}`
    : "Waiting for acquisition";
  get("analysis-state").textContent = quality
    ? (quality.provisional ? `Last ${quality.preview_seconds} s · preview` : "Final") : "";
  get("valid").textContent = quality?.valid_windows ?? "–";
  get("rejected").textContent = quality?.rejected_windows ?? "–";
  get("coverage").textContent = quality?.usable_fraction != null
    ? `${(100 * quality.usable_fraction).toFixed(1)}%` : "–";
  get("missing").textContent = session.id ? session.missing_samples : "–";
  const reasons = [...Object.entries(quality?.stream_reasons ?? {}), ...Object.entries(quality?.channel_reasons ?? {})];
  get("reasons").replaceChildren(...reasons.map(([reason, count]) => {
    const item = document.createElement("li");
    item.textContent = `${reason.replaceAll("_", " ")} · ${count}`;
    return item;
  }));
  const latest = features?.latest_valid_window;
  get("features").textContent = latest
    ? `${features.names.length} features per channel · latest valid window ${latest.start_s.toFixed(1)}–${latest.end_s.toFixed(1)} s`
    : quality?.provisional === false ? "No usable analysis window in this session."
    : "Waiting for a usable analysis window.";
  updateButtons();
  draw(state);
}

async function request(path, config) {
  const response = await fetch(api + path, config);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

async function poll() {
  if (polling || busy) return;
  polling = true;
  const requestRevision = revision;
  try {
    const next = await request("state");
    if (requestRevision === revision) render(next);
  } catch {
    if (requestRevision === revision) get("connection").textContent = "Monitor unreachable";
  } finally {
    polling = false;
  }
}

async function action(name, body = {}) {
  if (busy) return;
  revision++;
  busy = true;
  get("error").hidden = true;
  updateButtons();
  try {
    render(await request(name, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }));
  } catch (error) {
    get("error").textContent = error.message;
    get("error").hidden = false;
  } finally {
    busy = false;
    updateButtons();
  }
}

for (const name of ["connect", "stop", "disconnect"]) get(name).onclick = () => action(name);
controls.addEventListener("submit", event => {
  event.preventDefault();
  const data = new FormData(controls);
  const duration_s = Number(data.get("duration_s"));
  const scenario = data.get("scenario");
  const config = { rate_hz: Number(data.get("rate_hz")), seed: Number(data.get("seed")), duration_s };
  if (scenario === "noise") config.noise_uv = 500;
  if (scenario === "drops") config.faults = [{ kind: "drop_samples", start_s: 0, duration_s }];
  if (scenario === "flat") config.faults = [{ kind: "flat", start_s: 0, duration_s, channels: ["SIM-2", "SIM-3"] }];
  if (scenario === "gap") {
    config.faults = [{ kind: "interruption", start_s: duration_s * .4, duration_s: duration_s * .2 }];
  }
  action("start", config);
});
window.addEventListener("resize", () => { if (current) draw(current); });
poll();
setInterval(poll, 250);
