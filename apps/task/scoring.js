const INTERRUPTIONS = new Set(["hidden", "page_exit", "operator_stop", "layout_change"]);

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

    if (event.type === "block_start" && start === null) {
      start = event.tMs;
    } else if (event.type === "interruption" && INTERRUPTIONS.has(event.reason)) {
      end = event.tMs;
      status = "interrupted";
      interruption = event.reason;
    } else if (event.type === "timeout" && start !== null && event.tMs >= start + durationMs) {
      end = start + durationMs;
      status = "completed";
    } else if (event.type === "toggle" && start !== null && event.tMs < start + durationMs
               && items.has(event.itemId)) {
      const wasSelected = selected.delete(event.itemId);
      const latencyMs = event.tMs - start;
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
    interaction_rate: complete ? firstSelections.size * 60000 / durationMs : null,
    selectedIds: [...selected], firstTargetSelectionMs, history,
  };
}
