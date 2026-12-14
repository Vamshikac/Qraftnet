import { extractBehaviorFeatures } from "/game/analysis/behavior-features.js";

export const SUMMARY_SCHEMA = "qraftnet-demo-session-v1";
export const WEBCAM_SCHEMA = "qraftnet-webcam-summary-v1";

export function webcamSummary(input, sessionId) {
  if (input == null) {
    return { availability: "unavailable", compatibility: "not_evaluated", reason: "webcam_adapter_unavailable" };
  }
  if (input.schema !== WEBCAM_SCHEMA || input.session_id !== sessionId
      || !Array.isArray(input.metrics) || input.metrics.length > 32) {
    throw new Error("Invalid webcam summary or session ID.");
  }
  const names = new Set();
  const metrics = input.metrics.map(metric => {
    if (typeof metric?.name !== "string" || !/^[a-z][a-z0-9_]{0,47}$/.test(metric.name)
        || !Number.isFinite(metric.value) || typeof metric.unit !== "string"
        || metric.unit.length > 24 || names.has(metric.name)) {
      throw new Error("Invalid webcam metric.");
    }
    names.add(metric.name);
    return { name: metric.name, value: metric.value, unit: metric.unit };
  });
  const scored = input.scored;
  if (scored && (scored.schema !== "qraftnet-scored-webcam-v1" || !Array.isArray(scored.rounds) || scored.rounds.length > 12)) {
    throw new Error("Invalid scored webcam summary.");
  }
  return {
    availability: metrics.length || scored ? "available" : "unavailable",
    compatibility: "not_evaluated", schema: WEBCAM_SCHEMA,
    ...(metrics.length || scored ? { metrics } : { reason: "no_webcam_measurements" }),
    ...(scored ? { scored: structuredClone(scored) } : {}),
  };
}

export function mapAnchors(anchors, state, probes) {
  const simulatorClock = state?.timing;
  const acquiredThrough = state?.session?.scheduled_samples / state?.source?.rate_hz;
  const valid = probes.filter(({ clockId, sendMs, receiveMs, serverS }) =>
    clockId === simulatorClock?.clock_id
    && [sendMs, receiveMs, serverS].every(Number.isFinite) && receiveMs >= sendMs);
  const best = valid.reduce((current, candidate) =>
    current && current.receiveMs - current.sendMs <= candidate.receiveMs - candidate.sendMs ? current : candidate, null);
  if (!best || !Number.isFinite(simulatorClock?.acquisition_started_s)
      || !Number.isFinite(acquiredThrough) || simulatorClock.clock_domain !== "simulator_monotonic_seconds") {
    return { status: "unavailable", game_anchors: anchors };
  }
  const offset = probe => probe.serverS - (probe.sendMs + probe.receiveMs) / 2000;
  const rttMs = best.receiveMs - best.sendMs;
  const offsets = valid.map(offset);
  const spread = (Math.max(...offsets) - Math.min(...offsets)) * 1000;
  const lowestOffset = Math.max(...valid.map(probe => probe.serverS - probe.receiveMs / 1000));
  const highestOffset = Math.min(...valid.map(probe => probe.serverS - probe.sendMs / 1000));
  if (lowestOffset > highestOffset + .005) {
    return { status: "inconsistent_clock_probes", clock_id: simulatorClock.clock_id,
      probe_count: valid.length, observed_offset_spread_ms: spread, game_anchors: anchors };
  }
  const uncertaintyS = rttMs / 2000;
  return {
    status: "estimated_software_clock_mapping",
    clock_id: simulatorClock.clock_id,
    method: "minimum_round_trip_midpoint",
    probe_count: valid.length,
    round_trip_ms: rttMs,
    half_round_trip_ms: rttMs / 2,
    observed_offset_spread_ms: spread,
    browser_to_simulator_offset_s: offset(best),
    acquisition_started_s: simulatorClock.acquisition_started_s,
    acquisition_scheduled_end_s: acquiredThrough,
    game_anchors: anchors.map(anchor => {
      const seconds = anchor.browserMs / 1000 + offset(best) - simulatorClock.acquisition_started_s;
      const coverage = seconds + uncertaintyS < 0 ? "before_acquisition"
        : seconds - uncertaintyS >= acquiredThrough ? "after_acquisition"
        : seconds - uncertaintyS >= 0 && seconds + uncertaintyS < acquiredThrough ? "within_schedule"
        : "boundary_uncertain";
      return { ...anchor, estimated_acquisition_s: seconds, schedule_relation: coverage };
    }),
  };
}

export function buildSessionSummary(game, eegState, probes = [], webcam = null, eegReason = null) {
  const features = extractBehaviorFeatures(game);
  const sessionId = features.session_id;
  if (!sessionId) throw new Error("An identified Astro Rescue export is required.");
  const eeg = eegState?.schema === "qraftnet-eeg-monitor-v1" && eegState.source?.kind === "synthetic"
    && eegState.session?.id === sessionId ? eegState : null;
  const usable = eeg?.session.delivered_samples > 0;
  return {
    schema: SUMMARY_SCHEMA,
    purpose: "local_integration_demo",
    session_id: sessionId,
    status: features.session.status,
    modalities: {
      behaviour: {
        availability: features.session.completed_rounds ? "available" : "unavailable",
        source: "astro_rescue", compatibility: "incompatible_with_balladeer_models",
        features,
      },
      eeg: {
        availability: usable ? "available" : "unavailable",
        source: "synthetic", compatibility: "incompatible_with_balladeer_models",
        reason: eegReason ?? (eeg ? (usable ? null : "no_simulated_samples") : "no_matching_simulator_session"),
        state: eeg ? { source: eeg.source, connection: eeg.connection, session: eeg.session,
          quality: eeg.quality, features: eeg.features, feature_available: eeg.availability.features } : null,
      },
      webcam: webcamSummary(webcam, sessionId),
    },
    timing: { game_clock: game.capture.clock, ...mapAnchors(game.capture.anchors, eeg, probes) },
    prediction: { available: false, reason: "live_demo_outside_retrospective_model_domain" },
    limitations: [
      "EEG is simulated. The summary contains no participant prediction.",
      "Clock mapping estimates software times. Physical onset, hardware timing and drift are unverified.",
      "Game and EEG features describe their respective acquisition intervals. No aligned feature windows are fused.",
      "Astro Rescue observations and retrospective BALLADEER results are separate.",
    ],
  };
}
