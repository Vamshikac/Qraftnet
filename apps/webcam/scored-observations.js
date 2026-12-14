import { orientationDifference } from "./observations.js";

const AXES = ["yaw", "pitch", "roll"];
const MAX_PAIR_MS = 500;
const MOVEMENT_DEG = 5;

function accumulator() {
  const axes = Object.fromEntries(AXES.map(axis => [axis, { sum: 0, min: Infinity, max: -Infinity }]));
  let sampled = 0, tracked = 0, imageFailures = 0, oriented = 0, latest;
  let nearMs = 0, awayMs = 0, pairMs = 0, movements = 0;
  return {
    add(frame, prior) {
      sampled++;
      if (frame.imageFailed) imageFailures++;
      if (!frame.pose) return;
      tracked++;
      if (frame.angles) {
        latest = frame.angles;
        oriented++;
        for (const axis of AXES) {
          const value = latest[axis], stats = axes[axis];
          stats.sum += value;
          stats.min = Math.min(stats.min, value);
          stats.max = Math.max(stats.max, value);
        }
      }
      if (!prior) return;
      const interval = frame.time - prior.time;
      if (interval <= 0 || interval > MAX_PAIR_MS) return;
      pairMs += interval;
      if (orientationDifference(prior.pose, frame.pose) >= MOVEMENT_DEG) movements++;
      if (frame.near !== undefined && prior.near !== undefined) {
        const near = interval * (Number(frame.near) + Number(prior.near)) / 2;
        nearMs += near;
        awayMs += interval - near;
      }
    },
    snapshot(calibrated) {
      const orientation = oriented ? Object.fromEntries(AXES.map(axis => {
        const { sum, min, max } = axes[axis];
        return [axis, { mean: sum / oriented, min, max, latest: latest[axis] }];
      })) : null;
      return {
        sampled_frames: sampled, tracked_frames: tracked, failed_image_frames: imageFailures,
        tracking_coverage: sampled ? tracked / sampled : null,
        orientation_frames: oriented, orientation,
        orientation_unavailable_reason: oriented ? null : !sampled ? "no_scored_samples"
          : !calibrated ? "neutral_reference_unset" : !tracked ? "no_usable_pose" : "orientation_unavailable",
        near_neutral_s: nearMs + awayMs ? nearMs / 1000 : null,
        away_from_neutral_s: nearMs + awayMs ? awayMs / 1000 : null,
        movement_observed_s: pairMs ? pairMs / 1000 : null,
        movement_events: pairMs ? movements : null,
        movements_per_minute: pairMs ? movements * 60000 / pairMs : null,
      };
    },
  };
}

export function createScoredObservations(calibrated) {
  const session = accumulator();
  const rounds = new Map();
  let active, prior;
  return {
    begin(id, start, duration) {
      if (rounds.has(id)) return;
      prior = null;
      active = { id, start, end: start + duration, measurement: accumulator() };
      rounds.set(id, active.measurement);
    },
    end(id) {
      if (active?.id !== id) return;
      active = prior = null;
    },
    add(time, quality, reference) {
      if (!active || time < active.start || time >= active.end) return;
      const frame = { time, pose: quality.pose, imageFailed: Boolean(quality.frameReason), ...reference };
      active.measurement.add(frame, prior);
      session.add(frame, prior);
      prior = frame.pose ? frame : null;
    },
    snapshot() {
      return {
        schema: "qraftnet-scored-webcam-v1", calibration: calibrated ? "ready" : "neutral_reference_unset",
        session: session.snapshot(calibrated),
        rounds: [...rounds].map(([round_id, observation]) => ({ round_id, ...observation.snapshot(calibrated) })),
      };
    },
  };
}
