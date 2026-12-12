export function createEventLog(clock = () => performance.now()) {
  const origin = clock();
  const events = [];
  const now = () => clock() - origin;
  return {
    now,
    originMs: origin,
    relativeTime: timestamp => Number.isFinite(timestamp) && timestamp >= origin ? timestamp - origin : null,
    record(type, blockId, details = {}, tMs = now()) {
      if (!Number.isFinite(tMs) || tMs < (events.at(-1)?.tMs ?? 0)) {
        throw new Error("Monotonic clock moved backwards");
      }
      const event = Object.freeze({ ...details, seq: events.length + 1, type, blockId, tMs });
      events.push(event);
      return event;
    },
    snapshot: () => events.slice(),
  };
}
