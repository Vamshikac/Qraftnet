import { scoreBlock as score } from "/task/scoring.js";
import { send } from "./game-clock.js";

export function scoreBlock(...args) {
  const result = score(...args);
  const { status, hits, commissions, omissions } = result;
  send("score", performance.timeOrigin + performance.now(), { score: { status, hits, commissions, omissions } });
  return result;
}
