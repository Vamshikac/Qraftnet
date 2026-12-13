import { createEventLog as createLog } from "/task/event-log.js";

let run;

export function send(kind, instant, extra = {}) {
  if (window.parent !== window && run) {
    window.parent.postMessage({ source: "astro-rescue-bridge-v1", run, kind, instant, ...extra }, location.origin);
  }
}
export function createEventLog() {
  const origin = performance.now();
  const log = createLog(() => performance.now() - origin);
  run = crypto.randomUUID();
  return {
    ...log,
    record(...args) {
      const event = log.record(...args);
      send(event.type, performance.timeOrigin + origin + event.tMs);
      return event;
    },
  };
}
