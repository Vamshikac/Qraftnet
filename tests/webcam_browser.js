import { createCapture } from "../apps/webcam/capture.js";
import { createObservations, frameQuality, orientationDifference, poseQuality, relativeHeadAngles, summaryPacket } from "../apps/webcam/observations.js";
import { createScoredObservations } from "../apps/webcam/scored-observations.js";

const results = document.getElementById("results");
let passed = 0, failed = 0;
const expect = (value, message) => { if (!value) throw new Error(message); };
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const wait = async (condition, label) => {
  const end = performance.now() + 18000;
  do {
    if (condition()) return;
    await sleep(35);
  } while (performance.now() < end);
  throw new Error(label);
};
async function test(name, run) {
  try {
    await run();
    passed++;
    results.textContent += `PASS ${name}\n`;
  } catch (error) {
    failed++;
    results.textContent += `FAIL ${name} · ${error.message}\n`;
  }
}
const rgba = (...gray) => new Uint8ClampedArray(gray.flatMap(value => [value, value, value, 255]));
const face = [{ x: .25, y: .2 }, { x: .75, y: .3 }, { x: .5, y: .8 }];
function matrix(angle = 0) {
  const cos = Math.cos(angle * Math.PI / 180);
  const sin = Math.sin(angle * Math.PI / 180);
  return { rows: 4, columns: 4, data: [cos, 0, -sin, 0, 0, 1, 0, 0, sin, 0, cos, 0, 0, 0, 0, 1] };
}
const pose = angle => poseQuality({ faceLandmarks: [face], facialTransformationMatrixes: [matrix(angle)] });

await test("technical frame and single-face quality", () => {
  expect(frameQuality(rgba(100, 160), 640, 480).reason === null, "Usable lighting rejected");
  expect(frameQuality(rgba(10, 20), 640, 480).reason === "dark_frame", "Dark frame accepted");
  expect(frameQuality(rgba(230, 255), 640, 480).reason === "bright_frame", "Bright frame accepted");
  expect(frameQuality(rgba(100, 105), 640, 480).reason === "low_contrast", "Low contrast accepted");
  expect(frameQuality(rgba(100, 160), 100, 100).reason === "low_resolution", "Low resolution accepted");
  expect(poseQuality({ faceLandmarks: [] }).reason === "no_face", "Absent face accepted");
  expect(poseQuality({ faceLandmarks: [face, face] }).reason === "multiple_faces", "Two faces accepted");
  expect(poseQuality({ faceLandmarks: [[...face, { x: .01, y: .2 }]] }).reason === "face_framing", "Cropping accepted");
  expect(poseQuality({ faceLandmarks: [face] }).reason === "pose_unavailable", "Missing transform accepted");
  expect(Math.abs(orientationDifference(pose(0).pose, pose(30).pose) - 30) < 1e-9, "Rotation arithmetic changed");
  const reference = pose(0).pose;
  const pitch = relativeHeadAngles(reference, [1, 0, 0, 0, 0, -1, 0, 1, 0]).pitch;
  const roll = relativeHeadAngles(reference, [0, 1, 0, -1, 0, 0, 0, 0, 1]).roll;
  expect(pitch === 90 && roll === -90, "Pitch or roll convention changed");
});

await test("reference, movement, missing observations and summary", () => {
  const observed = createObservations();
  observed.beginReference(0);
  for (let frame = 1; frame <= 8; frame++) observed.add(frame * 200, pose(0));
  observed.add(1800, pose(30));
  expect(Math.abs(observed.snapshot().headAngles.yaw - 30) < 1e-9, "Signed yaw convention changed");
  observed.add(2000, { reason: "no_face", pose: null });
  expect(observed.snapshot().headAngles === null, "A rejected frame retained stale angles");
  observed.add(2200, pose(0));
  const summary = observed.snapshot();
  expect(summary.referenceStatus === "ready" && summary.referenceCount === 3, "Stable reference not recorded");
  expect(Math.abs(summary.nearReferenceFraction - 2 / 3) < 1e-9, "Reference fraction wrong");
  expect(summary.stepCount === 8 && summary.rejected.no_face === 1, "A rejected gap was bridged");
  const packet = summaryPacket(crypto.randomUUID(), summary);
  expect(Object.keys(packet).length === 3 && packet.metrics.every(metric => Number.isFinite(metric.value)), "Invalid summary packet");
  expect(summaryPacket(crypto.randomUUID(), createObservations().snapshot()).metrics.length === 0, "Empty input fabricated metrics");
  const missed = createObservations();
  missed.beginReference(0);
  missed.add(5200, { reason: "no_face", pose: null });
  expect(missed.snapshot().referenceStatus === "expired" && missed.snapshot().nearReferenceFraction === null,
         "No-face frames established a reference");
});

await test("calibration handoff and scored-only movement estimates", () => {
  const setup = createObservations();
  setup.beginReference(0);
  for (let frame = 1; frame <= 8; frame++) setup.add(frame * 200, pose(0));
  const play = setup.forNewSession(true);
  expect(play.snapshot().sampled === 0 && play.snapshot().referenceStatus === "ready", "Setup frames survived the handoff or the reference was lost");
  expect(setup.forNewSession().snapshot().referenceStatus === "unset", "Standalone reset reused a reference");
  const scored = createScoredObservations(true);
  const add = (time, quality) => scored.add(time, quality, play.add(time, quality));
  scored.begin("lumen-1", 2000, 1000);
  add(1900, pose(30));
  add(2000, pose(30));
  add(2200, pose(-30));
  add(2400, { reason: "no_face", pose: null });
  add(2600, pose(0));
  add(2800, pose(0));
  add(3000, pose(30));
  scored.end("lumen-1");
  add(3150, pose(30));
  scored.begin("lumen-2", 4000, 1000);
  add(4050, pose(0));
  const { session, rounds } = scored.snapshot();
  expect(session.sampled_frames === 6 && session.tracked_frames === 5, "Non-scored or missing frames were counted incorrectly");
  expect(Math.abs(session.orientation.yaw.min + 30) < 1e-9 && Math.abs(session.orientation.yaw.max - 30) < 1e-9,
    "Opposite signed directions were lost");
  expect(session.near_neutral_s === .2 && session.away_from_neutral_s === .2 && session.movement_events === 1 &&
    session.movements_per_minute === 150, "Duration or movement rate crossed an invalid frame, round or break");
  expect(rounds[1].near_neutral_s === null && rounds[1].movements_per_minute === null,
    "Unsupported single-frame intervals have fabricated values");
});

await test("permission denial and cancellation release local resources", async () => {
  const video = document.createElement("video");
  let closed = 0;
  const detector = () => ({ close() { closed++; } });
  const denied = createCapture(video, {
    loadDetector: async () => detector(),
    media: { async getUserMedia(options) {
      expect(options.audio === false, "Microphone was requested");
      throw new DOMException("Test denial", "NotAllowedError");
    } },
  });
  expect(denied.snapshot().status === "idle", "Camera was requested before opt-in");
  await denied.start();
  expect(denied.snapshot().reason === "permission_denied" && closed === 1 && video.srcObject === null, "Denial cleanup failed");
  let release, stopped = 0;
  const cancelled = createCapture(video, {
    loadDetector: async () => detector(),
    media: { getUserMedia: () => new Promise(resolve => { release = resolve; }) },
  });
  const pending = cancelled.start();
  await wait(() => release, "Permission request not reached");
  cancelled.stop();
  release({ getTracks: () => [{ stop() { stopped++; } }] });
  await pending;
  expect(stopped === 1 && closed === 2 && video.srcObject === null, "Cancelled camera permission leaked a track");
});

if (new URLSearchParams(location.search).has("vendor")) {
  await test("local MediaPipe, opt-in UI, session isolation and release", async () => {
    const image = new Image();
    image.src = "/tmp/webcam-vendor-portrait.jpg";
    await image.decode();
    const preview = document.createElement("iframe");
    preview.title = "Webcam test preview";
    preview.width = "1100";
    preview.height = "760";
    document.body.append(preview);
    await new Promise(resolve => {
      preview.onload = resolve;
      preview.src = "../apps/webcam/";
    });
    const win = preview.contentWindow;
    const get = id => win.document.getElementById(id);
    const canvas = win.document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 480;
    const ctx = canvas.getContext("2d");
    let frame = 0;
    const emit = () => {
      ctx.fillStyle = "#525252";
      ctx.fillRect(0, 0, 640, 480);
      const width = image.naturalWidth * .8;
      // Frame the vendor portrait as a webcam subject rather than shrinking the full photograph.
      ctx.drawImage(image, (image.naturalWidth - width) / 2, 0, width, width * .75, 0, 0, 640, 480);
      ctx.fillStyle = frame++ % 2 ? "#ffffff" : "#121212";
      ctx.fillRect(0, 0, 12, 12);
    };
    emit();
    const stream = canvas.captureStream(12);
    const timer = setInterval(emit, 80);
    let requested = 0;
    win.navigator.mediaDevices.getUserMedia = async options => {
      expect(options.audio === false, "Microphone was requested");
      requested++;
      return stream;
    };
    try {
      expect(get("status").textContent === "Camera off" && requested === 0, "Camera requested before opt-in");
      get("start").click();
      await wait(() => get("status").textContent === "Camera active", "Local detector or preview did not start");
      try {
        await wait(() => Number.parseFloat(get("usable").textContent) > 0, "Vendor fixture did not yield a usable pose");
      } catch (error) {
        throw new Error(`${error.message} · ${get("status").textContent} · sampled ${get("sampled").textContent} · ${get("rejections").textContent}`);
      }
      const display = get("preview-display");
      const video = get("video");
      const overlay = get("landmarks");
      const mirror = get("mirror");
      const isMirrored = () => new DOMMatrix(win.getComputedStyle(display).transform).a === -1;
      expect(mirror.checked && isMirrored(), "Preview was not mirrored by default");
      display.parentElement.style.aspectRatio = "16 / 9";
      const sameBox = () => ["x", "y", "width", "height"].every(key =>
        video.getBoundingClientRect()[key] === overlay.getBoundingClientRect()[key]);
      expect(video.parentElement === display && overlay.parentElement === display && sameBox()
             && win.getComputedStyle(video).objectFit === "contain" && win.getComputedStyle(overlay).objectFit === "contain"
             && overlay.width === video.videoWidth && overlay.height === video.videoHeight,
             "Letterboxed landmark overlay does not share the displayed video geometry");
      const overlayPixels = () => overlay.getContext("2d").getImageData(0, 0, overlay.width, overlay.height).data;
      const points = overlayPixels();
      expect(points.some((value, index) => index % 4 === 3 && value > 0), "The detector landmarks were not drawn");
      const raw = win.document.createElement("canvas");
      raw.width = raw.height = 12;
      const rawContext = raw.getContext("2d", { willReadFrequently: true });
      const rawSample = () => {
        rawContext.drawImage(video, 0, 0, 12, 12);
        return rawContext.getImageData(0, 0, 12, 12).data;
      };
      const pixels = rawSample();
      const active = win.qraftnetWebcam.activeSessionId();
      const before = JSON.stringify(win.qraftnetWebcam.summaryFor(active));
      mirror.click();
      expect(!isMirrored() && sameBox(), "Turning off the mirror misaligned the overlay");
      expect(rawSample().every((value, index) => value === pixels[index]), "The mirror altered raw video pixels");
      expect(overlayPixels().every((value, index) => index % 4 !== 3 || value === points[index]),
             "The mirror altered the intrinsic landmark mask");
      expect(JSON.stringify(win.qraftnetWebcam.summaryFor(active)) === before, "The mirror changed feature state");
      mirror.click();
      expect(isMirrored() && sameBox(), "Turning the mirror back on misaligned the overlay");
      preview.width = "390";
      expect(sameBox() && win.document.documentElement.scrollWidth <= win.innerWidth,
             "The mirrored video and overlay did not stay aligned at mobile width");
      const standalone = win.qraftnetWebcam.activeSessionId();
      const game = crypto.randomUUID();
      win.qraftnetWebcam.beginSession(game);
      expect(get("sampled").textContent === "0", "Prior observations carried into a new session");
      let foreignRejected = false;
      try { win.qraftnetWebcam.summaryFor(standalone); } catch { foreignRejected = true; }
      expect(foreignRejected, "Old session could read current camera observations");
      get("reference").click();
      await wait(() => get("neutral").textContent === "100.0%", "Stable real-model reference unavailable");
      const summary = win.qraftnetWebcam.summaryFor(game);
      expect(summary.session_id === game && summary.metrics.some(metric => metric.name === "near_reference_fraction"),
             "Session-bound reference metric missing");
      get("stop").click();
      expect(stream.getTracks().every(track => track.readyState === "ended") && get("video").srcObject === null,
             "Stop left a camera track open");
      expect(display.hidden && !overlayPixels().some(value => value), "Stop left the landmark overlay visible");
      expect(!get("download").disabled && requested === 1, "Derived summary did not survive stop");
    } finally {
      clearInterval(timer);
      for (const track of stream.getTracks()) track.stop();
      preview.remove();
    }
  });
}

results.textContent += `${passed} passed, ${failed} failed`;
results.dataset.status = failed ? "failed" : "passed";
