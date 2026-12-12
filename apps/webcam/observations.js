// Technical demo thresholds. They carry no behavioural or clinical interpretation.
export const FRAME_INTERVAL_MS = 200;
const MAX_STEP_INTERVAL_MS = 500;
const REFERENCE_FRAMES = 8;
const REFERENCE_TIMEOUT_MS = 5000;
const REFERENCE_STABILITY_DEG = 10;
const NEAR_REFERENCE_DEG = 20;

export const QC_REASONS = [
  "low_resolution", "dark_frame", "bright_frame", "low_contrast",
  "no_face", "multiple_faces", "face_framing", "pose_unavailable",
];

export function frameQuality(rgba, width, height) {
  if (width < 320 || height < 240 || !rgba.length || rgba.length % 4 !== 0) {
    return { reason: "low_resolution", luma: null };
  }
  let sum = 0;
  let squares = 0;
  for (let index = 0; index < rgba.length; index += 4) {
    const value = .2126 * rgba[index] + .7152 * rgba[index + 1] + .0722 * rgba[index + 2];
    sum += value;
    squares += value ** 2;
  }
  const count = rgba.length / 4;
  const luma = sum / count;
  const contrast = Math.sqrt(Math.max(0, squares / count - luma ** 2));
  const reason = luma < 35 ? "dark_frame" : luma > 220 ? "bright_frame"
    : contrast < 12 ? "low_contrast" : null;
  return { reason, luma };
}

function rotation(matrix) {
  if (matrix?.rows !== 4 || matrix.columns !== 4 || matrix.data?.length !== 16) return null;
  // Relative rotation angles are unchanged if both flattened blocks are transposed.
  const block = [0, 1, 2, 4, 5, 6, 8, 9, 10].map(index => matrix.data[index]);
  const scale = Math.sqrt(block.reduce((sum, value) => sum + value ** 2, 0) / 3);
  if (!Number.isFinite(scale) || scale < 1e-6) return null;
  const r = block.map(value => value / scale);
  const determinant = r[0] * (r[4] * r[8] - r[5] * r[7]) - r[1] * (r[3] * r[8] - r[5] * r[6])
    + r[2] * (r[3] * r[7] - r[4] * r[6]);
  return Math.abs(determinant - 1) <= .05 ? r : null;
}

export function poseQuality(result) {
  const faces = result?.faceLandmarks ?? [];
  if (faces.length !== 1) return { reason: faces.length ? "multiple_faces" : "no_face", pose: null };
  const points = faces[0];
  if (points.length < 3 || points.some(({ x, y }) => !Number.isFinite(x) || !Number.isFinite(y))) {
    return { reason: "face_framing", pose: null };
  }
  const xs = points.map(point => point.x);
  const ys = points.map(point => point.y);
  const left = Math.min(...xs), top = Math.min(...ys);
  const right = Math.max(...xs), bottom = Math.max(...ys);
  if (left < .02 || top < .02 || right > .98 || bottom > .98 || right - left < .18 || right - left > .8) {
    return { reason: "face_framing", pose: null };
  }
  const pose = rotation(result.facialTransformationMatrixes?.[0]);
  return { reason: pose ? null : "pose_unavailable", pose };
}

export function orientationDifference(left, right) {
  const dot = left.reduce((sum, value, index) => sum + value * right[index], 0);
  return Math.acos(Math.max(-1, Math.min(1, (dot - 1) / 2))) * 180 / Math.PI;
}

export function createObservations() {
  let sampled = 0, usable = 0, referenceCount = 0, nearReference = 0;
  let lastTime = -Infinity, previous, reference, calibration;
  let stepCount = 0, stepSum = 0;
  let referenceStatus = "unset";
  const rejected = Object.fromEntries(QC_REASONS.map(reason => [reason, 0]));

  function updateReference(time, pose) {
    if (!calibration) return;
    if (time >= calibration.deadline) {
      calibration = null;
      referenceStatus = reference ? "ready" : "expired";
      return;
    }
    if (!pose || (calibration.first && orientationDifference(calibration.first, pose) > REFERENCE_STABILITY_DEG)) {
      calibration.first = null;
      calibration.count = 0;
      return;
    }
    calibration.first ??= pose;
    if (++calibration.count === REFERENCE_FRAMES) {
      reference = pose;
      referenceCount = nearReference = 0;
      calibration = null;
      referenceStatus = "ready";
    }
  }

  return {
    beginReference(time) {
      calibration = { deadline: time + REFERENCE_TIMEOUT_MS, first: null, count: 0 };
      referenceStatus = "sampling";
    },
    add(time, quality) {
      if (!Number.isFinite(time) || time <= lastTime) return;
      lastTime = time;
      sampled++;
      const pose = quality.pose;
      updateReference(time, pose);
      if (!pose) {
        rejected[quality.reason]++;
        previous = null;
        return;
      }
      usable++;
      if (previous && time - previous.time <= MAX_STEP_INTERVAL_MS) {
        stepSum += orientationDifference(previous.pose, pose);
        stepCount++;
      }
      previous = { time, pose };
      if (reference) {
        referenceCount++;
        if (orientationDifference(reference, pose) <= NEAR_REFERENCE_DEG) nearReference++;
      }
    },
    snapshot() {
      return {
        sampled, usable, rejected: { ...rejected }, referenceStatus, referenceCount,
        nearReferenceFraction: referenceCount ? nearReference / referenceCount : null,
        meanHeadStepDeg: stepCount ? stepSum / stepCount : null,
        stepCount,
      };
    },
  };
}

export function summaryPacket(sessionId, values) {
  if (typeof sessionId !== "string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(sessionId)) {
    throw new Error("Provide an anonymous session UUID4.");
  }
  const metrics = [];
  const include = (name, value, unit) => {
    if (Number.isFinite(value)) metrics.push({ name, value, unit });
  };
  if (values.sampled) {
    include("sampled_frames", values.sampled, "frames");
    include("usable_pose_frames", values.usable, "frames");
    include("usable_pose_fraction", values.usable / values.sampled, "fraction");
    for (const reason of QC_REASONS) include(reason + "_frames", values.rejected[reason], "frames");
    include("mean_adjacent_head_step", values.meanHeadStepDeg, "degrees");
    include("head_steps", values.stepCount, "pairs");
    include("near_reference_fraction", values.nearReferenceFraction, "fraction");
    include("reference_compared_frames", values.referenceCount, "frames");
  }
  return { schema: "qraftnet-webcam-summary-v1", session_id: sessionId, metrics };
}
