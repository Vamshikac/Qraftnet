import { createObservations, frameQuality, FRAME_INTERVAL_MS, poseQuality, summaryPacket } from "./observations.js";
import { createScoredObservations } from "./scored-observations.js";

export async function localPoseDetector() {
  const base = new URL("./vendor/", import.meta.url);
  const { FaceLandmarker, FilesetResolver } = await import(new URL("vision_bundle.mjs", base).href);
  const runtime = await FilesetResolver.forVisionTasks(new URL("wasm", base).href);
  return FaceLandmarker.createFromOptions(runtime, {
    baseOptions: { modelAssetPath: new URL("face_landmarker.task", base).href },
    runningMode: "VIDEO",
    numFaces: 2,
    outputFacialTransformationMatrixes: true,
    outputFaceBlendshapes: false,
  });
}

export function createCapture(video, {
  onChange = () => {}, onPreviewLandmarks, media = navigator.mediaDevices, loadDetector = localPoseDetector,
} = {}) {
  const canvas = document.createElement("canvas");
  canvas.width = 64;
  canvas.height = 48;
  const pixels = canvas.getContext("2d", { willReadFrequently: true });
  let observations = createObservations();
  let scored;
  let status = "idle", reason = null, sessionId = null, version = 0;
  let stream, detector, cancelFrame, lastSample, lastMediaTime;

  function snapshot() {
    return { status, reason, sessionId, ...observations.snapshot() };
  }

  function stop(message = null) {
    version++;
    cancelFrame?.();
    cancelFrame = null;
    for (const track of stream?.getTracks() ?? []) track.stop();
    stream = null;
    video.srcObject = null;
    detector?.close();
    detector = null;
    pixels.clearRect(0, 0, canvas.width, canvas.height);
    status = message ? "unavailable" : "stopped";
    reason = message;
    onPreviewLandmarks?.(null);
    onChange(snapshot());
  }

  function watch(attempt) {
    function frame(now) {
      if (attempt !== version || status !== "running") return;
      if (video.readyState >= 2 && video.currentTime !== lastMediaTime && now - lastSample >= FRAME_INTERVAL_MS) {
        lastSample = now;
        lastMediaTime = video.currentTime;
        try {
          pixels.drawImage(video, 0, 0, canvas.width, canvas.height);
          const quality = frameQuality(pixels.getImageData(0, 0, canvas.width, canvas.height).data,
                                       video.videoWidth, video.videoHeight);
          const result = quality.reason ? null : detector.detectForVideo(video, now);
          const faces = result?.faceLandmarks;
          const measured = quality.reason ? { reason: quality.reason, frameReason: quality.reason, pose: null }
            : { ...poseQuality(result), faces: faces?.length ?? 0 };
          const relative = observations.add(now, measured);
          scored?.add(performance.timeOrigin + now, measured, relative);
          onPreviewLandmarks?.(faces?.length === 1 ? faces[0] : null);
          onChange(snapshot());
        } catch {
          stop("processing_unavailable");
          return;
        }
      }
      schedule();
    }
    function schedule() {
      if (typeof video.requestVideoFrameCallback === "function") {
        const pending = video.requestVideoFrameCallback(frame);
        cancelFrame = () => video.cancelVideoFrameCallback(pending);
      } else {
        const pending = requestAnimationFrame(frame);
        cancelFrame = () => cancelAnimationFrame(pending);
      }
    }
    schedule();
  }

  async function start() {
    if (status === "starting" || status === "running") return;
    observations = createObservations();
    scored = null;
    sessionId = null;
    lastSample = -Infinity;
    lastMediaTime = -1;
    reason = null;
    if (!media?.getUserMedia) {
      stop("camera_api_unavailable");
      return;
    }
    const attempt = ++version;
    status = "starting";
    onChange(snapshot());
    let loaded;
    try {
      loaded = await loadDetector();
    } catch {
      if (attempt === version) stop("pose_model_unavailable");
      return;
    }
    if (attempt !== version) {
      loaded.close();
      return;
    }
    detector = loaded;
    let acquired;
    try {
      acquired = await media.getUserMedia({ audio: false, video: {
        width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user",
      } });
    } catch (error) {
      if (attempt === version) stop(error.name === "NotAllowedError" ? "permission_denied" : "camera_unavailable");
      return;
    }
    if (attempt !== version) {
      for (const track of acquired.getTracks()) track.stop();
      return;
    }
    stream = acquired;
    for (const track of stream.getVideoTracks()) {
      track.addEventListener("ended", () => { if (attempt === version) stop("camera_disconnected"); }, { once: true });
    }
    try {
      video.srcObject = stream;
      await video.play();
    } catch {
      if (attempt === version) stop("preview_unavailable");
      return;
    }
    if (attempt !== version) return;
    sessionId = crypto.randomUUID();
    status = "running";
    onChange(snapshot());
    watch(attempt);
  }

  return {
    start, stop, snapshot,
    beginSession(id, { preserveNeutral = false, scoredRounds = false } = {}) {
      if (status !== "running") throw new Error("Start an opted-in camera capture first.");
      summaryPacket(id, observations.snapshot());
      if (id === sessionId) return;
      observations = observations.forNewSession(preserveNeutral);
      scored = scoredRounds ? createScoredObservations(observations.snapshot().referenceStatus === "ready") : null;
      sessionId = id;
      onChange(snapshot());
    },
    beginReference() {
      if (status !== "running") return;
      observations.beginReference(performance.now());
      onChange(snapshot());
    },
    beginRound(id, start, duration) {
      scored?.begin(id, start, duration);
    },
    endRound(id) {
      scored?.end(id);
    },
    summaryFor(id) {
      if (!sessionId || id !== sessionId) throw new Error("The camera summary belongs to a different session.");
      const packet = summaryPacket(id, observations.snapshot());
      return scored ? { ...packet, scored: scored.snapshot() } : packet;
    },
  };
}
