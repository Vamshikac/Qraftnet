import { protocol as variedProtocol, fixedProtocol, rules, practice, makeBoard, makeRuleCheck } from "./protocol.js";
import { createEventLog } from "./event-log.js";
import { scoreSession } from "./scoring.js";
import { createImmersion } from "./immersion.js";

const get = id => document.getElementById(id);
const protocol = new URLSearchParams(location.search).get("mode") === "fixed" ? fixedProtocol : variedProtocol;
const [home, mission, stage, phase, instruction, detail, grid, next, stop, download, restart,
  timer, feedback, summary] = [
  "home", "mission", "stage", "phase", "instruction", "detail", "board", "next", "stop",
  "download", "restart", "timer", "feedback", "summary",
].map(get);

const [route, rounds, pause, destination] = ["route", "rounds", "pause", "destination"].map(get);
let log = createEventLog();
let presentationEvents = [];
let active, finishTimer, ticker;
let blockIndex = 0;
let roundIndex = 0;
let lastCheckedRule;
const block = () => protocol.blocks[blockIndex];
const round = () => block().rounds[roundIndex];
const missionRule = () => rules[block().ruleId ?? "two-striped"];
const immersion = createImmersion(document, window, (type, details) => {
  presentationEvents.push({ type, ...details, tMs: log.now() });
});
const welcome = "Hi, explorer! I’m NOVA. Ready to help the aliens on Planet Lumen?";

function screen(label, title, text, note, mode = "", presentation = {}) {
  immersion.show({ text: `${text} ${note}`.trim(), ...presentation,
    location: mode === "live" ? "scored" : "mission", blockId: block().id, roundId: round().id });
  mission.dataset.mode = mode;
  home.hidden = true;
  mission.hidden = false;
  phase.textContent = label;
  stage.textContent = title;
  instruction.textContent = text;
  detail.textContent = note;
  grid.replaceChildren();
  summary.replaceChildren();
  route.replaceChildren();
  rounds.replaceChildren();
  feedback.textContent = "";
  for (const control of [next, stop, download, restart, timer, summary, pause, route, rounds]) {
    control.hidden = true;
  }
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
    button.setAttribute("aria-label", `${item.antennae === 1 ? "One antenna" : "Two antennae"}, ${item.striped ? "striped" : "plain"} belly`);
    button.setAttribute("aria-pressed", "false");
    // Classes are generated solely from the frozen stimulus vocabulary.
    button.innerHTML = `<span aria-hidden="true" class="alien ${item.color} shape-${item.shape ?? "round"} antenna-${item.antennae}">
      <i class="antenna"></i><i class="body"><i class="eyes"></i><i class="belly ${item.striped ? "striped" : ""}"></i></i>
      </span><span class="check" aria-hidden="true">✓</span>`;
    button.onclick = event => onPick(item, button, event);
    return button;
  }));
}

function showTutorial() {
  blockIndex = 0;
  roundIndex = 0;
  lastCheckedRule = null;
  destination.textContent = protocol.blocks[0].name;
  screen("Flight training", "Spot the right alien", rules["two-striped"].text,
    "Pick the creature that has both features. Tap it again to undo your choice.", "",
    { effect: "launch", text: `Let’s practice. ${rules["two-striped"].text} Tap to select an alien. Tap it again to undo.` });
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
  screen("Flight training", "Practice rescue", rules["two-striped"].text,
    "Take your time. Pick an alien to mark it and pick it again to undo.");
  draw(makeBoard(practice), practice.columns, (_, button) => {
    button.setAttribute("aria-pressed", String(button.getAttribute("aria-pressed") !== "true"));
  });
  action("Check practice", () => {
    const selected = [...grid.children].filter(cell => cell.getAttribute("aria-pressed") === "true");
    const targets = makeBoard(practice).filter(item => item.target).map(item => item.id);
    const correct = selected.length === targets.length && selected.every(cell => targets.includes(cell.dataset.item));
    feedback.textContent = correct ? "Ready for launch!" : "Try again. Every pick should have two antennae and stripes.";
    if (correct) action("View rescue route", () => {
      log.record("session_start", null);
      showRoute();
    });
  });
}

function offerStop() {
  stop.hidden = false;
  stop.onclick = () => active ? finish("interruption", "operator_stop") : endSession("incomplete", "operator_stop");
}

function showRoute() {
  destination.textContent = block().name;
  screen("Mission route", "Choose your next planet", "Follow the rescue route in order.",
    "Read each mission’s search rule before launching.", "route", blockIndex
      ? { effect: "hyperspace", text: `Next stop, ${block().name}! Open its briefing to learn the mission rule.` }
      : { text: "Training complete. Select Planet Lumen to open your first mission briefing." });
  route.hidden = false;
  protocol.blocks.forEach((planet, index) => {
    const choice = document.createElement("button");
    choice.type = "button";
    choice.className = "planet-choice";
    choice.disabled = index !== blockIndex;
    const state = index < blockIndex ? "Complete" : index === blockIndex ? "Ready" : "Locked";
    choice.dataset.planet = planet.id;
    choice.dataset.state = state.toLowerCase();
    const marker = document.createElement("span");
    marker.className = "planet-marker";
    marker.setAttribute("aria-hidden", "true");
    const title = document.createElement("strong");
    title.textContent = planet.name;
    const label = document.createElement("span");
    label.className = "planet-state";
    label.textContent = state;
    choice.append(marker, title, label);
    if (index === blockIndex) choice.onclick = showBriefing;
    route.append(choice);
  });
  offerStop();
}

function showBriefing() {
  const rule = missionRule();
  screen("Mission briefing", block().name, block().briefing,
    `${rule.text} You have ${round().durationMs / 1000} seconds for each round.`, "briefing", { effect: "arrival" });
  if (lastCheckedRule === rule.id) action("Begin timed search", startBlock);
  else action("Try the mission rule", showRuleCheck);
  offerStop();
}

function showRuleCheck() {
  const rule = missionRule();
  screen("Unscored rule check", "Which alien matches?", rule.text,
    "Choose the one alien that matches both clues.");
  draw(makeRuleCheck(rule.id, round().seed), 4, (item, button) => {
    for (const cell of grid.children) cell.setAttribute("aria-pressed", String(button === cell));
    feedback.textContent = item.target ? "That’s the match. You’re ready to launch."
      : "Check the antennae and belly again. Both clues need to match.";
    next.hidden = !item.target;
    if (item.target) action("Begin timed search", () => {
      lastCheckedRule = rule.id;
      startBlock();
    });
  });
  offerStop();
}

function startBlock() {
  const config = round();
  const board = makeBoard(config);
  active = { config, blockId: block().id, start: null };
  const current = active;
  screen(`Round ${roundIndex + 1} of ${block().rounds.length} · Mission ${blockIndex + 1} of ${protocol.blocks.length}`,
    block().name, missionRule().text, "", "live");
  timer.hidden = false;
  offerStop();
  timer.textContent = `${Math.ceil(config.durationMs / 1000)}s`;
  grid.dataset.pending = "";
  recordRound("round_prepare");
  draw(board, config.columns, (item, button, event) => {
    if (active !== current || active.start === null) return;
    const captured = log.now();
    if (captured >= active.start + config.durationMs) return finish("timeout", null, captured);
    recordRound("toggle", { itemId: item.id, input: event.detail === 0 ? "keyboard_or_assistive" : "pointer",
      inputTMs: log.relativeTime(event.timeStamp) }, captured);
    button.setAttribute("aria-pressed", String(button.getAttribute("aria-pressed") !== "true"));
  });
  for (const button of grid.children) button.disabled = true;
  requestAnimationFrame(frameTs => {
    if (active !== current) return;
    if (document.hidden) return finish("interruption", "hidden");
    if (!boardFits()) return finish("interruption", "layout_change");
    delete grid.dataset.pending;
    active.start = recordRound("round_start", { frameTMs: log.relativeTime(frameTs) }).tMs;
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
    ticker = setInterval(updateTimer, 50);
  });
}

function recordRound(type, details = {}, observed = log.now()) {
  const { id: roundId, ruleId } = active.config;
  return log.record(type, active.blockId, { ...details, roundId, ...(ruleId ? { ruleId } : {}) }, observed);
}

function finish(type, reason = null, observed = log.now()) {
  if (!active) return;
  clearTimeout(finishTimer);
  clearInterval(ticker);
  recordRound(type, reason ? { reason } : {}, observed);
  active = null;
  delete grid.dataset.pending;
  if (type === "interruption") return endSession("incomplete", reason);
  const completedPlanet = roundIndex + 1 === block().rounds.length;
  if (completedPlanet && blockIndex + 1 === protocol.blocks.length) return endSession("completed");
  screen("Rescue progress", completedPlanet ? "Mission complete" : "Round complete",
    completedPlanet ? `${block().name} rescue complete.` : `Round ${roundIndex + 1} of ${block().rounds.length} complete.`,
    "Continue when you’re ready.", "progress", { effect: "rescue", mood: "happy",
      progress: (roundIndex + 1) / block().rounds.length,
      text: completedPlanet ? "Mission complete! You can take a break before we fly to the next planet."
        : "Round complete! Take a short break or continue when you’re ready." });
  const advance = () => {
    if (!completedPlanet) {
      roundIndex++;
      startBlock();
    } else {
      blockIndex++;
      roundIndex = 0;
      showRoute();
    }
  };
  const nextLabel = completedPlanet ? "Continue to rescue route" : "Begin next round";
  action(nextLabel, advance);
  offerStop();
  pause.hidden = false;
  pause.onclick = () => {
    log.record("pause", null);
    screen("Rescue progress", "Rest in orbit", "Take your time.", "", "",
      { text: "Rest your eyes for a moment. Continue when you’re ready." });
    action(nextLabel, () => {
      log.record("resume", null);
      advance();
    });
    offerStop();
  };
}

function endSession(status, reason = null) {
  log.record("session_end", null, { status, reason });
  const report = scoreSession(protocol, log.snapshot());
  screen("Mission debrief", status === "completed" ? "Rescue complete" : "Rescue ended early",
    status === "completed" ? "Your rescue team is back in orbit." : "Your completed rounds are included below.",
    reason === "layout_change" ? "Keep the full grid visible in a larger window during timed rounds." : "", "results",
    status === "completed" ? { effect: "celebration", mood: "happy", progress: 1,
      text: "All rounds complete! Our rescue ship is back in orbit. Thanks for exploring with me." } : {});
  summary.hidden = false;
  for (const [label, value] of [
    ["Session", status === "completed" ? "Complete" : "Incomplete"],
    ["Completed missions", `${report.completedMissions} / ${report.plannedMissions}`],
    ["Completed rounds", `${report.completedRounds} / ${report.plannedRounds}`],
    ["Correct picks", report.completedRounds ? report.hits : "—"],
    ["Missed targets", report.completedRounds ? report.omissions : "—"],
    ["Other picks", report.completedRounds ? report.commissions : "—"],
    ["Interaction rate (items/min)", report.interaction_rate?.toFixed(1) ?? "—"],
  ]) {
    const term = document.createElement("dt");
    const number = document.createElement("dd");
    term.textContent = label;
    number.textContent = value;
    const metric = document.createElement("div");
    metric.append(term, number);
    summary.append(metric);
  }
  rounds.hidden = false;
  report.blocks.forEach((mission, index) => {
    const title = document.createElement("h3");
    title.textContent = protocol.blocks[index].name;
    const list = document.createElement("ul");
    mission.rounds.forEach((round, index) => {
      const { status, score } = round;
      const item = document.createElement("li");
      item.textContent = `Round ${index + 1} · ${status === "completed"
        ? `${score.hits} correct, ${score.omissions} missed, ${score.commissions} other · ${score.interaction_rate.toFixed(1)} items/min`
        : status.replace("_", " ")}`;
      list.append(item);
    });
    const card = document.createElement("section");
    card.className = "result-card";
    card.append(title, list);
    rounds.append(card);
  });
  download.hidden = false;
  restart.hidden = false;
}

get("launch").onclick = showTutorial;
immersion.show({ location: "home", text: welcome });
restart.onclick = () => {
  destination.textContent = protocol.blocks[0].name;
  mission.hidden = true;
  home.hidden = false;
  immersion.show({ location: "home", text: welcome });
  log = createEventLog();
  presentationEvents = [];
  get("launch").focus();
};
download.onclick = () => {
  const events = log.snapshot();
  const report = scoreSession(protocol, events);
  const payload = { schemaVersion: protocol === fixedProtocol ? 2 : 3, purpose: "synthetic_demo", protocol,
    status: report.status, events, report, presentationEvents: presentationEvents.slice() };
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
