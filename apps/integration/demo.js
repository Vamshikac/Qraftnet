import { buildSessionSummary, webcamSummary } from "./session.js";

const frame = document.getElementById("game");
const eegEnabled = document.getElementById("use-eeg");
const status = document.getElementById("status");
const details = document.getElementById("summary-data") ?? document.getElementById("summary");
const download = document.getElementById("download-summary") ?? document.getElementById("download");
const API = "/api/eeg/v1/";
const EEG_DURATION_S = 420;
let current, latestSummary;
let work = Promise.resolve();

async function request(path, body, session) {
  const sendMs = session?.clock.now();
  const response = await fetch(API + path, {
    signal: AbortSignal.timeout(8000),
    ...(body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }),
  });
  const result = await response.json();
  const receiveMs = session?.clock.now();
  if (!response.ok) {
    const error = new Error(result.error);
    error.status = response.status;
    throw error;
  }
  if (session && result.session?.id === session.id && result.timing) {
    session.probes.push({ sendMs, receiveMs, serverS: result.timing.server_monotonic_s,
      clockId: result.timing.clock_id });
  }
  return result;
}

function setStatus(session, text) {
  if (session === current) status.textContent = text;
}

async function startEEG(session) {
  if (!session.useEEG) return;
  try {
    await request("connect", {});
    const result = await request("start", { session_id: session.id, duration_s: EEG_DURATION_S }, session);
    if (result.session.id !== session.id) throw new Error("Acquisition ID mismatch.");
    session.eeg = result;
    setStatus(session, "Simulated EEG acquisition started.");
  } catch (error) {
    session.eegReason = error.status === 409 ? "simulator_busy" : "simulator_start_unavailable";
    setStatus(session, "Simulated EEG unavailable. The game can continue.");
    return;
  }
  try { await request("state", undefined, session); } catch { /* The start response still provides a clock probe. */ }
}

async function finalize(session, game) {
  if (session.useEEG) {
    try {
      const result = await request("stop", { session_id: session.id }, session);
      if (result.session.id !== session.id) throw new Error("Acquisition ID mismatch.");
      session.eeg = result;
      session.eegReason = null;
      try { await request("state", undefined, session); } catch { /* The final acquisition snapshot is intact. */ }
    } catch {
      session.eegReason ??= "simulator_finalization_unavailable";
    }
  }
  try {
    const summary = buildSessionSummary(game, session.eeg, session.probes, session.webcam, session.eegReason);
    if (session !== current) return;
    latestSummary = summary;
    details.textContent = JSON.stringify(summary, null, 2);
    download.disabled = false;
    eegEnabled.disabled = false;
    setStatus(session, `Session summary ready · EEG ${summary.modalities.eeg.availability} · Webcam ${summary.modalities.webcam.availability}`);
    window.dispatchEvent(new CustomEvent("qraftnet:session-summary", { detail: structuredClone(summary) }));
  } catch {
    setStatus(session, "The game export could not be replayed. The combined summary is unavailable.");
    if (session === current) eegEnabled.disabled = false;
  }
}

function resetSummary() {
  latestSummary = null;
  download.disabled = true;
  details.textContent = "";
}

function stopOnExit(session) {
  if (session?.useEEG && !session.ending) {
    return fetch(API + "stop", { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: session.id }) }).catch(() => {});
  }
}

function bindGame(gameWindow) {
  if (!gameWindow.document.getElementById("launch")) return;
  if (current && !current.ending) {
    const previous = current;
    work = work.then(() => stopOnExit(previous));
    current = null;
    eegEnabled.disabled = false;
    status.textContent = "Game reloaded. Begin a new demo session.";
  }
  const gameClock = gameWindow.performance;
  gameWindow.addEventListener("astro-rescue:anchor", event => {
    if (event.detail.eventType !== "session_start" || current?.id === event.detail.sessionId) return;
    const session = { id: event.detail.sessionId, clock: gameClock, probes: [], useEEG: eegEnabled.checked };
    current = session;
    resetSummary();
    eegEnabled.disabled = true;
    if (!session.useEEG) session.eegReason = "simulator_disabled_for_demo";
    setStatus(session, session.useEEG ? "Starting simulated EEG…" : "Game running with simulated EEG disabled.");
    work = work.then(() => startEEG(session));
    window.dispatchEvent(new CustomEvent("qraftnet:session-start", { detail: { session_id: session.id } }));
  });
  gameWindow.addEventListener("astro-rescue:session-finalized", event => {
    const id = event.detail.capture.sessionId;
    if (current && current.id !== id) return;
    if (!current) current = { id, clock: gameClock, probes: [], useEEG: false, eegReason: "start_anchor_not_observed" };
    const session = current;
    if (session.ending) return;
    window.dispatchEvent(new CustomEvent("qraftnet:before-session-summary", { detail: { session_id: id } }));
    session.ending = true;
    setStatus(session, "Preparing session summary…");
    work = work.then(() => finalize(session, event.detail));
  });
}

window.qraftnetDemo = Object.freeze({
  activeSessionId: () => current && !current.ending ? current.id : null,
  latestSummary: () => structuredClone(latestSummary ?? null),
  submitWebcamSummary(input) {
    if (!current || current.ending) throw new Error("A running matching game session is required.");
    const observation = webcamSummary(input, current.id);
    current.webcam = input == null ? null : {
      schema: observation.schema, session_id: current.id, metrics: observation.metrics ?? [],
      ...(observation.scored ? { scored: observation.scored } : {}),
    };
  },
});

window.addEventListener("pagehide", () => stopOnExit(current));
download.addEventListener("click", () => {
  if (!latestSummary) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(latestSummary, null, 2)], { type: "application/json" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: "qraftnet-demo-session.json" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
if (frame) {
  frame.addEventListener("load", () => bindGame(frame.contentWindow));
  frame.src = "/game/";
} else {
  bindGame(window);
}
