import { makeBoard } from "./protocol.js";

const INTERRUPTIONS = new Set(["hidden", "page_exit", "operator_stop", "layout_change"]);

function latencySummary(values) {
  const count = values.length;
  const meanMs = count ? values.reduce((sum, value) => sum + value, 0) / count : null;
  const sdMs = count > 1
    ? Math.sqrt(values.reduce((sum, value) => sum + (value - meanMs) ** 2, 0) / (count - 1))
    : null;
  return { count, meanMs, sdMs };
}

export function scoreBlock(board, durationMs, events) {
  if (!Number.isFinite(durationMs) || durationMs <= 0 || !board.length) {
    throw new Error("Invalid block configuration");
  }
  const items = new Map(board.map(item => [item.id, item]));
  if (items.size !== board.length) throw new Error("Duplicate item");
  const selected = new Set();
  const firstSelections = new Map();
  const history = [];
  let start = null;
  let end = null;
  let prepared = null;
  let frameLateMs = null;
  let timeoutLateMs = null;
  const inputQueueMs = [];
  let status = "incomplete";
  let interruption = null;
  let previousTime = -1;
  let previousSeq = 0;

  for (const event of events) {
    if (!Number.isFinite(event.tMs) || event.tMs < 0 || event.tMs < previousTime
        || !Number.isInteger(event.seq) || event.seq <= previousSeq) {
      throw new Error("Invalid event order");
    }
    previousSeq = event.seq;
    previousTime = event.tMs;
    if (end !== null) throw new Error("Event after block end");

    if (event.type === "round_prepare" && prepared === null && start === null) {
      prepared = event.tMs;
    } else if (["block_start", "round_start"].includes(event.type) && start === null
               && (prepared !== null || event.type === "block_start")) {
      start = event.tMs;
      frameLateMs = Number.isFinite(event.frameTMs) && event.frameTMs >= 0 && event.frameTMs <= start
        ? start - event.frameTMs : null;
    } else if (event.type === "interruption" && INTERRUPTIONS.has(event.reason)) {
      end = event.tMs;
      status = "interrupted";
      interruption = event.reason;
    } else if (event.type === "timeout" && start !== null && event.tMs >= start + durationMs) {
      end = start + durationMs;
      status = "completed";
      timeoutLateMs = event.tMs - end;
    } else if (event.type === "toggle" && start !== null && event.tMs < start + durationMs
               && items.has(event.itemId)) {
      const wasSelected = selected.delete(event.itemId);
      const latencyMs = event.tMs - start;
      if (Number.isFinite(event.inputTMs) && event.inputTMs >= 0 && event.inputTMs <= event.tMs) {
        inputQueueMs.push(event.tMs - event.inputTMs);
      }
      if (!wasSelected) {
        selected.add(event.itemId);
        if (!firstSelections.has(event.itemId)) firstSelections.set(event.itemId, latencyMs);
      }
      history.push({ itemId: event.itemId, action: wasSelected ? "deselect" : "select",
        latencyMs, seq: event.seq });
    } else {
      throw new Error("Invalid block event");
    }
  }

  const targets = board.filter(item => item.target).length;
  const hits = [...selected].filter(id => items.get(id).target).length;
  const commissions = selected.size - hits;
  const complete = status === "completed";
  const firstTargetSelectionMs = [...firstSelections]
    .filter(([id]) => items.get(id).target)
    .map(([itemId, latencyMs]) => ({ itemId, latencyMs }));
  return {
    status, interruption, startMs: start, endMs: end, targets, distractors: board.length - targets,
    hits, commissions, omissions: complete ? targets - hits : null,
    unclickedItems: board.length - firstSelections.size,
    distinctCells: firstSelections.size,
    interaction_rate: complete ? firstSelections.size * 60000 / durationMs : null,
    selectedIds: [...selected], firstTargetSelectionMs, history,
    selectionTiming: latencySummary(firstTargetSelectionMs.map(event => event.latencyMs)),
    timing: { prepareToOnsetMs: prepared !== null && start !== null ? start - prepared : null,
      frameLateMs, timeoutLateMs, inputQueueMs: latencySummary(inputQueueMs) },
  };
}

function summarize(rounds) {
  const completed = rounds.filter(round => round.score.status === "completed");
  const sum = field => completed.reduce((total, round) => total + round.score[field], 0);
  const scoredMs = completed.reduce((total, round) => total + round.durationMs, 0);
  return {
    completedRounds: completed.length, plannedRounds: rounds.length, scoredMs,
    hits: sum("hits"), omissions: sum("omissions"), commissions: sum("commissions"),
    targets: sum("targets"), interaction_rate: scoredMs ? sum("distinctCells") * 60000 / scoredMs : null,
    selectionTiming: latencySummary(completed.flatMap(round =>
      round.score.firstTargetSelectionMs.map(event => event.latencyMs))),
  };
}

export function scoreSession(protocol, events) {
  const rounds = protocol.blocks.flatMap(block => block.rounds.map(round => ({ blockId: block.id, ...round })));
  const stored = new Map(rounds.map(round => [round.id, []]));
  if (!rounds.length || new Set(protocol.blocks.map(block => block.id)).size !== protocol.blocks.length
      || stored.size !== rounds.length || protocol.blocks.some(block => !block.rounds.length)) {
    throw new Error("Invalid session configuration");
  }
  let index = 0;
  let tMs = -1;
  let seq = 0;
  let started = false;
  let terminal = null;
  let roundOpen = false;
  let pause = null;
  const pauses = [];
  for (const event of events) {
    if (!Number.isFinite(event.tMs) || event.tMs < 0 || event.tMs < tMs || event.seq !== seq + 1 || terminal) {
      throw new Error("Invalid session event order");
    }
    tMs = event.tMs;
    seq = event.seq;
    if (event.type === "session_start" && !started && seq === 1) {
      started = true;
    } else if (!started) {
      throw new Error("Missing session start");
    } else if (event.type === "session_end" && !roundOpen
               && ["completed", "incomplete"].includes(event.status)
               && (event.status === "completed") === (index === rounds.length && !pause)) {
      terminal = event.status;
    } else if (event.type === "pause" && !roundOpen && !pause && index > 0 && index < rounds.length) {
      pause = { startMs: tMs, endMs: null };
      pauses.push(pause);
    } else if (event.type === "resume" && pause) {
      pause.endMs = tMs;
      pause = null;
    } else {
      const round = rounds[index];
      if (pause || !round || event.blockId !== round.blockId || event.roundId !== round.id
          || event.ruleId !== round.ruleId
          || (!roundOpen && event.type !== "round_prepare")) {
        throw new Error("Invalid round progression");
      }
      stored.get(round.id).push(event);
      roundOpen = true;
      if (event.type === "timeout" || event.type === "interruption") {
        roundOpen = false;
        if (event.type === "timeout") index++;
      }
    }
  }
  const blocks = protocol.blocks.map(block => {
    const rounds = block.rounds.map(round => {
      const events = stored.get(round.id);
      const score = scoreBlock(makeBoard(round), round.durationMs, events);
      return { roundId: round.id, durationMs: round.durationMs, seed: round.seed,
        ...(round.ruleId ? { ruleId: round.ruleId } : {}), score,
        status: events.length ? score.status : "not_started" };
    });
    const totals = summarize(rounds);
    return { blockId: block.id, rounds, ...totals,
      status: totals.completedRounds === totals.plannedRounds ? "completed"
        : rounds.every(round => round.status === "not_started") ? "not_started" : "incomplete" };
  });
  return { status: terminal ?? "incomplete", completedMissions: blocks.filter(block => block.status === "completed").length,
    plannedMissions: blocks.length, pauses, ...summarize(blocks.flatMap(block => block.rounds)), blocks };
}
