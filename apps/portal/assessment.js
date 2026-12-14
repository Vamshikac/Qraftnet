import "/integration/demo.js";
import { protocol, fixedProtocol } from "/game/protocol.js";

const get = id => document.getElementById(id);
const options = new URLSearchParams(location.search);
const source = ["archive", "none"].includes(options.get("eeg")) ? options.get("eeg") : "synthetic";
const cameraPanel = get("camera-panel");
const camera = get("assessment-camera");
const report = get("review-report");
const summary = get("assessment-result");
const demo = window.qraftnetDemo;
const launch = get("launch");
const activeProtocol = options.get("mode") === "fixed" ? fixedProtocol : protocol;
const durationByRound = new Map(activeProtocol.blocks.flatMap(block => block.rounds.map(round => [round.id, round.durationMs])));
let cameraSession;

get("use-eeg").checked = source === "synthetic";
document.body.prepend(get("assessment-setup"));

function stopCamera() {
  camera.contentWindow?.qraftnetWebcam?.stop();
  cameraSession = null;
}

function showCameraReadiness() {
  const state = camera.contentWindow?.qraftnetWebcam?.readiness();
  const starting = state?.status === "starting";
  const running = state?.status === "running";
  const ready = running && state.referenceStatus === "ready";
  launch.disabled = cameraPanel.open && (starting || (running && !ready));
  get("assessment-camera-status").textContent = ready ? "Neutral position saved. You can start the mission."
    : starting ? "Starting webcam…"
    : running ? "Set neutral reference in the preview. Face the screen and hold still."
    : "Webcam is optional. You can start the mission without it.";
}

cameraPanel.addEventListener("toggle", () => {
  if (!cameraPanel.open) stopCamera();
  else if (!camera.hasAttribute("src")) camera.src = "/webcam/";
  showCameraReadiness();
});
camera.addEventListener("load", () => {
  camera.contentWindow.addEventListener("qraftnet:webcam-state", showCameraReadiness);
  showCameraReadiness();
});
launch.addEventListener("click", () => {
  camera.inert = true;
  summary.hidden = true;
  report.hidden = true;
  sessionStorage.removeItem("qraftnet-pending-report");
});
get("restart").addEventListener("click", () => {
  camera.inert = false;
  summary.hidden = true;
});
let archiveId = source === "archive" ? options.get("replay") : null;
let sessionArchiveId;
window.addEventListener("qraftnet:session-start", () => {
  sessionArchiveId = archiveId;
  archiveId = null;
  const adapter = camera.contentWindow?.qraftnetWebcam;
  if (!cameraPanel.open || !adapter?.activeSessionId()) return;
  const id = demo.activeSessionId();
  adapter.beginSession(id, { preserveNeutral: true, scoredRounds: true });
  cameraSession = id;
});
window.addEventListener("astro-rescue:anchor", ({ detail }) => {
  if (detail.sessionId !== cameraSession) return;
  const adapter = camera.contentWindow?.qraftnetWebcam;
  if (detail.eventType === "round_start" && durationByRound.has(detail.roundId)) {
    adapter?.beginRound(detail.roundId, performance.timeOrigin + detail.browserMs, durationByRound.get(detail.roundId));
  } else if (["timeout", "interruption", "session_end"].includes(detail.eventType)) {
    adapter?.endRound(detail.roundId);
  }
});
window.addEventListener("qraftnet:before-session-summary", ({ detail }) => {
  if (detail.session_id === cameraSession) {
    demo.submitWebcamSummary(camera.contentWindow.qraftnetWebcam.summaryFor(cameraSession));
  }
});
window.addEventListener("astro-rescue:session-finalized", () => {
  summary.hidden = false;
  if (cameraSession || cameraPanel.open) stopCamera();
});
window.addEventListener("qraftnet:session-summary", event => {
  const pending = { ...event.detail, selected_eeg_source: source, historical_playback_id: sessionArchiveId ?? null };
  sessionStorage.setItem("qraftnet-pending-report", JSON.stringify(pending));
  report.hidden = false;
});
window.addEventListener("pagehide", stopCamera);
