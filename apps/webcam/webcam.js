import { createCapture } from "./capture.js";

const get = id => document.getElementById(id);
const video = get("video");
const display = get("preview-display");
const overlay = get("landmarks");
const drawing = overlay.getContext("2d");
const messages = {
  camera_api_unavailable: "Camera access unavailable. Open the localhost link in a supported browser.",
  pose_model_unavailable: "Camera processing unavailable. Run the local webcam asset setup and reload.",
  permission_denied: "Camera permission was declined.",
  camera_unavailable: "No usable camera is available.",
  camera_disconnected: "The camera disconnected.",
  preview_unavailable: "Camera preview is unavailable.",
  processing_unavailable: "Camera processing stopped.",
};
const referenceMessages = {
  unset: "Face the screen and hold still while setting a neutral reference.",
  sampling: "Hold still while the neutral reference is sampled.",
  expired: "Reference unavailable. Check lighting and framing, then try again.",
  ready: "Neutral reference set.",
};
const statusMessages = { idle: "Camera off", starting: "Starting camera processing…",
  running: "Camera active", stopped: "Camera stopped" };
const percentage = value => value == null ? "—" : `${(100 * value).toFixed(1)}%`;
let lastReadiness;

function render(snapshot) {
  const running = snapshot.status === "running";
  const starting = snapshot.status === "starting";
  const status = messages[snapshot.reason] ?? statusMessages[snapshot.status];
  if (status !== get("status").textContent) get("status").textContent = status;
  get("placeholder").hidden = running;
  get("placeholder").textContent = starting ? "Starting camera…" : "Camera off";
  display.hidden = !running;
  get("start").disabled = running || starting;
  get("stop").disabled = !running && !starting;
  get("reference").disabled = !running || snapshot.referenceStatus === "sampling";
  get("download").disabled = !snapshot.sessionId || !snapshot.sampled;
  get("sampled").textContent = snapshot.sampled;
  get("usable").textContent = percentage(snapshot.sampled ? snapshot.usable / snapshot.sampled : null);
  get("faces").textContent = !running || snapshot.faces == null ? "Not checked"
    : snapshot.faces === 0 ? "No face" : snapshot.faces === 1 ? "One face" : "Multiple faces";
  get("frame-quality").textContent = !running || !snapshot.lastFrame ? "Not sampled"
    : snapshot.lastFrame === "passed" ? "Passed" : snapshot.lastFrame.replaceAll("_", " ");
  get("observation").textContent = !running || !snapshot.sampled ? "Unavailable"
    : snapshot.headAngles ? "Frame checks and angles" : "Frame checks available";
  for (const axis of ["yaw", "pitch", "roll"]) {
    get(axis).textContent = running && snapshot.headAngles ? `${snapshot.headAngles[axis].toFixed(1)}°` : "—";
  }
  get("neutral").textContent = percentage(snapshot.nearReferenceFraction);
  get("movement").textContent = snapshot.meanHeadStepDeg == null ? "—" : `${snapshot.meanHeadStepDeg.toFixed(1)}°`;
  get("reference-status").textContent = referenceMessages[snapshot.referenceStatus];
  get("rejections").replaceChildren(...Object.entries(snapshot.rejected).filter(([, count]) => count).map(([reason, count]) => {
    const item = document.createElement("li");
    item.textContent = `${reason.replaceAll("_", " ")} · ${count}`;
    return item;
  }));
  const readiness = `${snapshot.status}:${snapshot.referenceStatus}`;
  if (lastReadiness !== readiness) {
    lastReadiness = readiness;
    window.dispatchEvent(new Event("qraftnet:webcam-state"));
  }
}

function drawLandmarks(points) {
  const { videoWidth: width, videoHeight: height } = video;
  if (width && height && (overlay.width !== width || overlay.height !== height)) {
    overlay.width = width;
    overlay.height = height;
  }
  drawing.clearRect(0, 0, overlay.width, overlay.height);
  if (!points || !width || !height) return;
  const radius = Math.max(1, Math.min(width, height) / 320);
  drawing.fillStyle = "#a2f0c9";
  drawing.beginPath();
  for (const { x, y } of points) {
    if (!(x >= 0 && x <= 1 && y >= 0 && y <= 1)) continue;
    const left = x * width, top = y * height;
    drawing.moveTo(left + radius, top);
    drawing.arc(left, top, radius, 0, 2 * Math.PI);
  }
  drawing.fill();
}

const capture = createCapture(video, { onChange: render, onPreviewLandmarks: drawLandmarks });
const mirror = get("mirror");
function updateMirror() {
  display.dataset.mirrored = String(mirror.checked);
}
mirror.addEventListener("change", updateMirror);
updateMirror();
get("start").onclick = capture.start;
get("stop").onclick = () => capture.stop();
get("reference").onclick = capture.beginReference;
get("download").onclick = () => {
  const summary = capture.summaryFor(capture.snapshot().sessionId);
  const url = URL.createObjectURL(new Blob([JSON.stringify(summary, null, 2)], { type: "application/json" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: "qraftnet-webcam-demo.json" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

function releaseCamera() {
  if (["starting", "running"].includes(capture.snapshot().status)) capture.stop();
}

window.addEventListener("pagehide", releaseCamera);
document.addEventListener("visibilitychange", () => { if (document.hidden) releaseCamera(); });
window.qraftnetWebcam = Object.freeze({
  beginSession: capture.beginSession,
  beginRound: capture.beginRound,
  endRound: capture.endRound,
  summaryFor: capture.summaryFor,
  readiness: () => {
    const { status, referenceStatus } = capture.snapshot();
    return { status, referenceStatus };
  },
  activeSessionId: () => capture.snapshot().status === "running" ? capture.snapshot().sessionId : null,
  stop: releaseCamera,
});
