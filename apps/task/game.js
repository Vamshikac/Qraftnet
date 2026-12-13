import { protocol, practice, makeBoard } from "./protocol.js";
import { createEventLog } from "./event-log.js";
import { scoreBlock } from "./scoring.js";

const get = id => document.getElementById(id);
const [home, mission, stage, phase, instruction, detail, grid, next, stop, download, restart,
  timer, feedback, summary] = [
  "home", "mission", "stage", "phase", "instruction", "detail", "board", "next", "stop",
  "download", "restart", "timer", "feedback", "summary",
].map(get);

let log, active, reports, board, finishTimer, ticker;
let blockIndex = 0;

function screen(label, title, text, note) {
  home.hidden = true;
  mission.hidden = false;
  phase.textContent = label;
  stage.textContent = title;
  instruction.textContent = text;
  detail.textContent = note;
  grid.replaceChildren();
  summary.replaceChildren();
  feedback.textContent = "";
  for (const control of [next, stop, download, restart, timer, summary]) control.hidden = true;
  window.scrollTo(0, 0);
  stage.focus({ preventScroll: true });
}

function action(label, handler) {
  next.textContent = label;
  next.onclick = handler;
  next.hidden = false;
}

function draw(items, columns, onPick) {
  grid.style.setProperty("--columns", columns);
  grid.replaceChildren(...items.map(item => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "cell";
    button.dataset.item = item.id;
    button.setAttribute("aria-label", `${item.antennae} antennae, ${item.striped ? "striped" : "plain"} belly`);
    button.setAttribute("aria-pressed", "false");
    // Classes are generated solely from the frozen stimulus vocabulary.
    button.innerHTML = `<span aria-hidden="true" class="alien ${item.color} antenna-${item.antennae}">
      <i class="antenna"></i><i class="body"><i class="eyes"></i><i class="belly ${item.striped ? "striped" : ""}"></i></i>
      </span><span class="check" aria-hidden="true">✓</span>`;
    button.onclick = event => onPick(item, button, event);
    return button;
  }));
}

function showTutorial() {
  log = createEventLog();
  reports = [];
  blockIndex = 0;
  screen("Flight training", "Spot the right alien", protocol.rule,
    "Pick the creature that has both features. Tap it again to undo your choice.");
  draw([
    { id: "training-target", antennae: 2, striped: true, color: "mint", target: true },
    { id: "training-other", antennae: 2, striped: false, color: "lilac", target: false },
  ], 2, (item, button) => {
    const selected = button.getAttribute("aria-pressed") === "true";
    button.setAttribute("aria-pressed", String(!selected));
    if (item.target && !selected) {
      feedback.textContent = "You found it! Two antennae and a striped belly.";
      action("Try the practice grid", showPractice);
    } else if (!item.target && !selected) {
      feedback.textContent = "This alien has a plain belly. Look for stripes, too.";
    } else {
      feedback.textContent = "";
    }
  });
}

function showPractice() {
  screen("Flight training", "Practice rescue", protocol.rule,
    "Take your time. Pick an alien to mark it and pick it again to undo.");
  draw(makeBoard(practice), practice.columns, (_, button) => {
    button.setAttribute("aria-pressed", String(button.getAttribute("aria-pressed") !== "true"));
  });
  action("Check practice", () => {
    const selected = [...grid.children].filter(cell => cell.getAttribute("aria-pressed") === "true");
    const targets = makeBoard(practice).filter(item => item.target).map(item => item.id);
    const correct = selected.length === targets.length && selected.every(cell => targets.includes(cell.dataset.item));
    feedback.textContent = correct ? "Ready for Lumen!" : "Try again. Every pick should have two antennae and stripes.";
    if (correct) action("Read mission briefing", showBriefing);
  });
}

function showBriefing() {
  const current = protocol.blocks[blockIndex];
  screen("Mission briefing", "Rescue on Lumen", protocol.rule,
    `You'll have ${current.durationMs / 1000} seconds. You can change any choice before time runs out.`);
  action("Begin timed search", startBlock);
}

function startBlock() {
  const config = protocol.blocks[blockIndex];
  board = makeBoard(config);
  active = { config, start: null };
  const current = active;
  screen("Live mission", "Lumen rescue grid", protocol.rule, "");
  timer.hidden = false;
  stop.hidden = false;
  timer.textContent = `${config.durationMs / 1000}s`;
  draw(board, config.columns, (item, button, event) => {
    if (!active || active.start === null) return;
    const captured = log.now();
    if (captured >= active.start + config.durationMs) return finish("timeout", null, captured);
    log.record("toggle", config.id, { itemId: item.id, input: event.detail === 0 ? "keyboard_or_assistive" : "pointer" }, captured);
    button.setAttribute("aria-pressed", String(button.getAttribute("aria-pressed") !== "true"));
  });
  for (const button of grid.children) button.disabled = true;
  stop.onclick = () => finish("interruption", "operator_stop");
  requestAnimationFrame(() => {
    if (active !== current) return;
    if (document.hidden) return finish("interruption", "hidden");
    if (!boardFits()) return finish("interruption", "layout_change");
    active.start = log.record("block_start", config.id).tMs;
    for (const button of grid.children) button.disabled = false;
    const updateTimer = () => {
      const remaining = active.start + config.durationMs - log.now();
      if (remaining <= 0) return finish("timeout");
      timer.textContent = `${Math.ceil(remaining / 1000)}s`;
    };
    const scheduleTimeout = () => {
      if (active !== current) return;
      const remaining = active.start + config.durationMs - log.now();
      if (remaining > 0) finishTimer = setTimeout(scheduleTimeout, remaining);
      else finish("timeout");
    };
    finishTimer = setTimeout(scheduleTimeout, config.durationMs);
    ticker = setInterval(updateTimer, 150);
  });
}

function finish(type, reason = null, observed = log.now()) {
  if (!active) return;
  clearTimeout(finishTimer);
  clearInterval(ticker);
  const { config } = active;
  active = null;
  log.record(type, config.id, reason ? { reason } : {}, observed);
  const score = scoreBlock(board, config.durationMs, log.snapshot().filter(event => event.blockId === config.id));
  reports.push({ blockId: config.id, score });
  const completed = score.status === "completed";
  screen("Mission debrief", completed ? "Search complete" : "Search interrupted",
    completed ? "Your rescue team is back in orbit." : "This round ended before the search could be scored in full.",
    completed ? "Here’s how this round went." : reason === "layout_change"
      ? "Keep the full grid visible in a larger window. The totals shown are choices recorded so far."
      : "The totals shown are choices recorded so far.");
  summary.hidden = false;
  for (const [label, value] of [
    ["Correct picks", score.hits], ["Missed targets", score.omissions ?? "—"],
    ["Other picks", score.commissions], ["Interaction rate (items/min)", score.interaction_rate?.toFixed(1) ?? "—"],
  ]) {
    const term = document.createElement("dt");
    const number = document.createElement("dd");
    term.textContent = label;
    number.textContent = value;
    summary.append(term, number);
  }
  if (completed && ++blockIndex < protocol.blocks.length) action("Next briefing", showBriefing);
  download.hidden = false;
  restart.hidden = false;
}

get("launch").onclick = showTutorial;
restart.onclick = () => {
  log = null;
  reports = [];
  mission.hidden = true;
  home.hidden = false;
  get("launch").focus();
};
download.onclick = () => {
  const complete = reports.length === protocol.blocks.length && reports.every(report => report.score.status === "completed");
  const payload = { schemaVersion: 1, purpose: "synthetic_demo", protocol,
    status: complete ? "completed" : "incomplete", events: log.snapshot(), blocks: reports };
  const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: "astro-rescue-demo.json" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
function interrupt(reason) {
  if (active) finish("interruption", reason);
}
function boardFits() {
  const bounds = grid.getBoundingClientRect();
  return bounds.top >= 0 && bounds.left >= 0 && bounds.bottom <= window.innerHeight
    && bounds.right <= document.documentElement.clientWidth;
}
document.addEventListener("visibilitychange", () => { if (document.hidden) interrupt("hidden"); });
window.addEventListener("pagehide", () => interrupt("page_exit"));
window.addEventListener("resize", () => interrupt("layout_change"));
window.addEventListener("scroll", () => { if (active && active.start !== null && !boardFits()) interrupt("layout_change"); });
