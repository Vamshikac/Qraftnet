import { createEventLog } from "./event-log.js";

const VERSION = "astro-rescue-capture-1";
const MARKERS = new Set([
  "session_start", "session_end", "round_prepare", "round_start", "timeout", "interruption", "pause", "resume",
]);
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

function newId(crypto) {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

function stimulusId(event) {
  return `${event.roundId}/${event.itemId}`;
}

function marker(event, originMs) {
  return {
    anchorId: `${event.sessionId}:${event.seq}`, eventSeq: event.seq, eventType: event.type,
    blockId: event.blockId, roundId: event.roundId ?? null,
    tMs: event.tMs, browserMs: originMs + event.tMs,
  };
}

export function createSessionCapture(protocolVersion, browser = window) {
  const log = createEventLog(() => browser.performance.now());
  const sessionId = newId(browser.crypto);
  const anchors = [];
  const clock = Object.freeze({ domain: "browser-performance", unit: "ms", originMs: log.originMs });
  return {
    now: log.now,
    relativeTime: log.relativeTime,
    snapshot: log.snapshot,
    sessionId,
    capture: () => ({ version: VERSION, sessionId, protocolVersion, clock, anchors: anchors.slice() }),
    record(type, blockId, details = {}, tMs = log.now()) {
      const event = log.record(type, blockId, {
        ...details, sessionId, ...(type === "toggle" ? { stimulusId: stimulusId(details) } : {}),
      }, tMs);
      if (MARKERS.has(type)) {
        const anchor = Object.freeze(marker(event, clock.originMs));
        anchors.push(anchor);
        const detail = Object.freeze({ ...anchor, sessionId, protocolVersion });
        // Delivery is asynchronous. Consumers use the timestamp rather than delivery time.
        browser.queueMicrotask(() => browser.dispatchEvent(new browser.CustomEvent("astro-rescue:anchor", { detail })));
      }
      return event;
    },
  };
}

export function validateSessionCapture(data) {
  const { capture, events } = data;
  if (capture === undefined) {
    if (events.some(event => event?.sessionId !== undefined || event?.stimulusId !== undefined)) {
      throw new Error("Capture metadata is missing for identified events.");
    }
    return null;
  }
  const { sessionId, clock, anchors } = capture ?? {};
  if (capture?.version !== VERSION || typeof sessionId !== "string" || !UUID.test(sessionId)
      || capture.protocolVersion !== data.protocol.version || clock?.domain !== "browser-performance"
      || clock.unit !== "ms" || !Number.isFinite(clock.originMs) || clock.originMs < 0 || !Array.isArray(anchors)) {
    throw new Error("Invalid session capture metadata.");
  }
  let index = 0;
  for (const event of events) {
    if (event?.sessionId !== sessionId || (event.type === "toggle" && event.stimulusId !== stimulusId(event))
        || (event.type !== "toggle" && event.stimulusId !== undefined)) {
      throw new Error("Event identity does not match the session capture.");
    }
    if (!MARKERS.has(event.type)) continue;
    const expected = marker(event, clock.originMs);
    const actual = anchors[index++];
    if (!Number.isFinite(expected.browserMs) || !actual || !Object.entries(expected).every(([key, value]) =>
      key === "browserMs" ? Number.isFinite(actual[key]) && Math.abs(actual[key] - value) <= 1e-6
        : actual[key] === value)) {
      throw new Error("Capture timing anchor does not match its gameplay event.");
    }
  }
  if (index !== anchors.length) throw new Error("Capture contains unmatched timing anchors.");
  return sessionId;
}
