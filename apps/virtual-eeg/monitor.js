const get = id => document.getElementById(id);
const controls = get("controls");
const source = get("source");
const recording = get("recording");
const canvas = get("waveform");
const plot = canvas.getContext("2d");
const api = "/api/eeg/v1/";
const colors = ["#9cf0ca", "#85cdf3", "#d5bbff", "#f6c693"];
let current, polling = false, busy = false, revision = 0;

function draw(state) {
  const channels = state.source.channel_names;
  const samples = state.latest_samples;
  const archived = state.source.kind === "balladeer_lossless_replay";
  const width = canvas.clientWidth;
  const lane = 76;
  const height = lane * channels.length;
  const pixelRatio = window.devicePixelRatio || 1;
  canvas.style.height = `${height}px`;
  canvas.setAttribute("aria-label", `${state.source.label} waveforms for ${channels.join(", ")} at ${state.source.rate_hz} Hz`);
  canvas.width = width * pixelRatio;
  canvas.height = height * pixelRatio;
  plot.scale(pixelRatio, pixelRatio);
  const rate = state.source.rate_hz;
  const end = Math.max(2, state.session.playback_elapsed_s);
  const start = end - 2;
  const left = Math.min(72, width / 4);
  // Archived exports can carry a DC offset. Centre only the display of each channel.
  const centres = channels.map((_, channel) => {
    if (!archived) return 0;
    const values = samples.map(sample => sample.values_uv[channel]).filter(value => value !== null);
    return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : 0;
  });
  let limit = 80;
  for (const sample of samples) {
    sample.values_uv.forEach((value, index) => {
      if (value !== null) limit = Math.max(limit, Math.abs(value - centres[index]));
    });
  }
  limit = Math.ceil(limit / 20) * 20;
  get("amplitude").textContent = `${archived ? "Display centred · " : ""}±${limit} µV per channel`;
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
      const x = left + (sample.playback_elapsed_s - start) / 2 * (width - left - 8);
      const y = mid - ((value - centres[channel]) / limit) * (lane / 2 - 6);
      const adjacent = previous && sample.sequence === previous.sequence + 1
        && sample.playback_elapsed_s - previous.playback_elapsed_s <= 1.5 / rate
        && (sample.counter - previous.counter + rate) % rate === 1;
      if (!adjacent) plot.moveTo(x, y);
      else plot.lineTo(x, y);
      previous = sample;
    }
    plot.stroke();
  });
}

function updateButtons() {
  const state = current?.connection;
  const archiveSelected = source.value === "archive";
  get("connect").disabled = busy || state !== "disconnected";
  get("start").disabled = busy || state !== "connected" || (archiveSelected && !recording.value);
  get("stop").disabled = busy || state !== "streaming";
  get("disconnect").disabled = busy || !state || state === "disconnected";
  source.disabled = busy || state === "streaming";
  recording.disabled = busy || state === "streaming";
  get("recording-label").hidden = !archiveSelected;
  for (const field of controls.querySelectorAll("[data-synthetic]")) {
    field.hidden = archiveSelected;
    field.firstElementChild.disabled = archiveSelected;
  }
}

function render(state) {
  current = state;
  const { connection, session, quality, features, availability } = state;
  const archived = state.source.kind === "balladeer_lossless_replay";
  const connectionText = connection[0].toUpperCase() + connection.slice(1);
  if (get("connection").textContent !== connectionText) get("connection").textContent = connectionText;
  get("source-badge").textContent = state.source.label;
  get("rate").textContent = `${archived ? `${state.source.device} · ` : ""}${state.source.rate_hz} Hz · ${state.source.channel_names.length} channels`;
  get("signal").textContent = availability.live_signal ? (archived ? "Replaying recorded samples" : "Receiving synthetic samples")
    : session.status === "running" ? "No recent signal"
    : session.id ? `Session ${session.status}.${state.latest_samples.length ? " Showing recent acquisition history." : ""}`
    : "Waiting for acquisition";
  get("analysis-state").textContent = quality
    ? (quality.provisional ? `Last ${quality.preview_seconds} s · preview` : "Final") : "";
  get("valid").textContent = quality?.valid_windows ?? "–";
  get("rejected").textContent = quality?.rejected_windows ?? "–";
  get("coverage").textContent = quality?.usable_fraction != null
    ? `${(100 * quality.usable_fraction).toFixed(1)}%` : "–";
  get("missing").textContent = session.id ? (session.missing_samples ?? "–") : "–";
  const reasons = [...Object.entries(quality?.stream_reasons ?? {}), ...Object.entries(quality?.channel_reasons ?? {})];
  get("reasons").replaceChildren(...reasons.map(([reason, count]) => {
    const item = document.createElement("li");
    item.textContent = `${reason.replaceAll("_", " ")} · ${count}`;
    return item;
  }));
  const latest = features?.latest_valid_window;
  get("features").textContent = latest
    ? `${features.names.length} features per channel · latest valid window ${latest.playback_start_s.toFixed(1)}–${latest.playback_end_s.toFixed(1)} s`
    : quality?.provisional === false ? "No usable analysis window in this session."
    : "Waiting for a usable analysis window.";
  get("model-state").textContent = archived
    ? "Historical replay · clinical validity unestablished · no model output"
    : "Research model unavailable for synthetic input.";
  get("historical").hidden = !archived;
  const game = state.historical_game;
  get("historical-game").textContent = game
    ? `Matched archived participant and session folder. Working speed by block ${game.working_speed_by_block.join(", ")}. Omissions ${game.omissions_by_block.join(", ")}. Commissions ${game.commissions_by_block.join(", ")}.`
    : "No verified archived gameplay summary is available for this recording.";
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
  if (source.value === "archive") {
    if (recording.value) action("replay", { recording_id: recording.value });
    return;
  }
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
source.addEventListener("change", updateButtons);
recording.addEventListener("change", updateButtons);
request("replay-catalog").then(({ recordings }) => {
  recording.replaceChildren(...recordings.map(entry => new Option(
    `${entry.label} · ${entry.rate_hz} Hz${entry.same_session_game_available ? " · matched game" : ""}`, entry.id)));
  if (recordings.length) {
    source.querySelector('[value="archive"]').disabled = false;
    recording.value = (recordings.find(entry => entry.same_session_game_available) ?? recordings[0]).id;
  }
  updateButtons();
}).catch(() => {});
window.addEventListener("resize", () => { if (current) draw(current); });
poll();
setInterval(poll, 250);
