import { rules } from "../protocol.js";
import { scoreSession } from "../scoring.js";
import { validateSessionCapture } from "../session-capture.js";

const FORMATS = { 2: "astro-rescue-0.2", 3: "astro-rescue-0.3" };
const ROUND_EVENTS = new Set(["round_prepare", "round_start", "toggle", "timeout", "interruption"]);
const SESSION_EVENTS = new Set(["session_start", "session_end", "pause", "resume"]);

function validateExport(data) {
  const { schemaVersion, protocol, events, purpose } = data ?? {};
  const varied = schemaVersion === 3;
  if (![2, 3].includes(schemaVersion) || protocol?.version !== FORMATS[schemaVersion]
      || purpose !== "synthetic_demo" || !Array.isArray(protocol.blocks) || !Array.isArray(events)) {
    throw new Error("Expected a schema 2 or 3 Astro Rescue demo export with raw events.");
  }
  for (const block of protocol.blocks) {
    if (typeof block?.id !== "string" || !block.id || !Array.isArray(block.rounds) || !block.rounds.length) {
      throw new Error("Invalid mission manifest.");
    }
    const rule = varied && Object.hasOwn(rules, block.ruleId) ? rules[block.ruleId] : null;
    if (varied) {
      const saved = protocol.rules?.[block.ruleId];
      if (!rule || saved?.id !== rule.id || saved.antennae !== rule.antennae || saved.striped !== rule.striped) {
        throw new Error("The exported rule does not match the supported stimulus rules.");
      }
    }
    for (const round of block.rounds) {
      if (typeof round?.id !== "string" || !round.id || !Number.isSafeInteger(round.durationMs)
          || round.durationMs <= 0 || round.layout !== (varied ? "balanced-v2" : "balanced-v1")
          || round.ruleId !== (rule?.id ?? undefined)) {
        throw new Error("Invalid round manifest or layout.");
      }
    }
  }
  for (const event of events) {
    if (SESSION_EVENTS.has(event?.type) && event.blockId === null && event.roundId === undefined
        && event.ruleId === undefined) continue;
    if (ROUND_EVENTS.has(event?.type) && typeof event.blockId === "string" && typeof event.roundId === "string") continue;
    throw new Error("Invalid gameplay event type or scope.");
  }
}

function ratio(numerator, denominator) {
  return denominator ? numerator / denominator : null;
}

function timingSummary(values) {
  if (!values.length) return { count: 0, mean_ms: null, median_ms: null, iqr_ms: null, sample_sd_ms: null };
  const ordered = values.slice().sort((a, b) => a - b);
  const quantile = p => {
    const position = (ordered.length - 1) * p;
    const lower = Math.floor(position);
    return ordered[lower] + (position - lower) * (ordered[Math.ceil(position)] - ordered[lower]);
  };
  const mean = ordered.reduce((sum, value) => sum + value, 0) / ordered.length;
  const sd = ordered.length > 1
    ? Math.sqrt(ordered.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (ordered.length - 1))
    : null;
  return { count: ordered.length, mean_ms: mean, median_ms: quantile(.5),
    iqr_ms: ordered.length > 1 ? quantile(.75) - quantile(.25) : null, sample_sd_ms: sd };
}

function summarize(rounds) {
  const complete = rounds.filter(round => round.status === "completed");
  const scoredMs = complete.reduce((sum, round) => sum + round.durationMs, 0);
  const result = {
    planned_rounds: rounds.length,
    completed_rounds: complete.length,
    interrupted_rounds: rounds.filter(round => round.status === "interrupted").length,
    incomplete_rounds: rounds.filter(round => round.status === "incomplete").length,
    not_started_rounds: rounds.filter(round => round.status === "not_started").length,
    planned_ms: rounds.reduce((sum, round) => sum + round.durationMs, 0),
    scored_ms: scoredMs,
    metrics: null,
  };
  if (!complete.length) return result;
  const sum = key => complete.reduce((total, { score }) => total + score[key], 0);
  const hits = sum("hits");
  const omissions = sum("omissions");
  const commissions = sum("commissions");
  const targets = sum("targets");
  const distractors = sum("distractors");
  const distinct = sum("distinctCells");
  const actions = complete.flatMap(({ score }) => score.history);
  const deselections = actions.filter(event => event.action === "deselect").length;
  result.metrics = {
    targets, distractors, hits, omissions, commissions, correct_rejections: distractors - commissions,
    hit_rate: ratio(hits, targets), omission_rate: ratio(omissions, targets),
    commission_rate: ratio(commissions, distractors), selection_precision: ratio(hits, hits + commissions),
    distinct_cells: distinct, selections: actions.length - deselections, deselections,
    interaction_rate: distinct * 60000 / scoredMs,
    first_target_selection: timingSummary(complete.flatMap(({ score }) =>
      score.firstTargetSelectionMs.map(event => event.latencyMs))),
    first_interaction: timingSummary(complete.flatMap(({ score }) =>
      score.history.length ? [score.history[0].latencyMs] : [])),
  };
  return result;
}

function roundFeatures(round) {
  const { score } = round;
  const launched = score.startMs !== null;
  return {
    round_id: round.roundId, rule_id: round.ruleId ?? "two-striped", seed: round.seed,
    status: round.status, ...summarize([round]),
    quality: {
      grid_onset_logged: launched, interruption: score.interruption,
      observed_toggles: launched ? score.history.length : null,
      prepare_to_onset_ms: score.timing.prepareToOnsetMs,
      frame_to_onset_ms: score.timing.frameLateMs,
      timeout_late_ms: score.timing.timeoutLateMs,
      input_timestamp_count: score.timing.inputQueueMs.count,
    },
  };
}

export function extractBehaviorFeatures(data) {
  validateExport(data);
  const sessionId = validateSessionCapture(data);
  // Derived browser summaries and presentation events are deliberately excluded.
  const replay = scoreSession(data.protocol, data.events);
  if (data.status !== undefined && data.status !== replay.status) {
    throw new Error("Exported session status does not match event replay.");
  }
  const closedBreaks = replay.pauses.filter(pause => pause.endMs !== null);
  return {
    feature_schema: "astro-rescue-behavior-1",
    source_schema: data.schemaVersion,
    ...(sessionId ? { session_id: sessionId } : {}),
    purpose: data.purpose,
    protocol: data.protocol.version,
    session: {
      status: replay.status, planned_missions: replay.plannedMissions, completed_missions: replay.completedMissions,
      ...summarize(replay.blocks.flatMap(block => block.rounds)),
      breaks: { closed: closedBreaks.length, open: replay.pauses.length - closedBreaks.length,
        closed_ms: closedBreaks.reduce((sum, pause) => sum + pause.endMs - pause.startMs, 0) },
    },
    missions: replay.blocks.map(block => ({
      block_id: block.blockId, rule_id: block.rounds[0].ruleId ?? "two-striped",
      status: block.status, ...summarize(block.rounds), rounds: block.rounds.map(roundFeatures),
    })),
  };
}
