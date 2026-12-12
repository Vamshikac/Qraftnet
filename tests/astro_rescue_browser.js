import { makeBoard, makeRuleCheck, practice, protocol, fixedProtocol, rules } from "../apps/task/protocol.js";
import { scoreBlock, scoreSession } from "../apps/task/scoring.js";
import { createEventLog } from "../apps/task/event-log.js";
import { createSessionCapture } from "../apps/task/session-capture.js";
import { extractBehaviorFeatures } from "../apps/task/analysis/behavior-features.js";

const results = document.querySelector("#results");
if (new URLSearchParams(location.search).has("parity")) window.astroBehaviorParity = [];
const captureParity = (name, raw) => window.astroBehaviorParity?.push({ name, raw, expected: extractBehaviorFeatures(raw) });
const fixture = [{ id: "t1", target: true }, { id: "t2", target: true }, { id: "d1", target: false }];
const start = ["block_start", 20];
const timeout = ["timeout", 120];
const toggle = (itemId, at) => ["toggle", at, { itemId }];
const score = (...rows) => scoreBlock(fixture, 100, rows.map(([type, tMs, extra], index) =>
  ({ type, tMs, seq: index + 1, ...extra })));
let failures = 0;
let passed = 0;

function equal(actual, expected) {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(`Expected ${JSON.stringify(expected)} but got ${JSON.stringify(actual)}`);
  }
}

function rejects(action) {
  let rejected = false;
  try { action(); } catch { rejected = true; }
  equal(rejected, true);
}

async function test(name, run) {
  try {
    await run();
    passed++;
    results.textContent += `PASS ${name}\n`;
  } catch (error) {
    failures++;
    results.textContent += `FAIL ${name}: ${error.message}\n`;
  }
}

await test("all correct picks", () => {
  const s = score(start, toggle("t1", 35), toggle("t2", 47), timeout);
  equal([s.hits, s.omissions, s.commissions], [2, 0, 0]);
  equal(s.firstTargetSelectionMs.map(e => e.latencyMs), [15, 27]);
});
await test("no response and exposed but unclicked items", () => {
  const s = score(start, timeout);
  equal([s.hits, s.omissions, s.commissions, s.interaction_rate, s.unclickedItems], [0, 2, 0, 0, 3]);
});
await test("incorrect final selection", () => {
  const s = score(start, toggle("d1", 70), timeout);
  equal([s.hits, s.omissions, s.commissions], [0, 2, 1]);
});
await test("deselection and correction history", () => {
  const s = score(start, toggle("t1", 22), toggle("d1", 30), toggle("t1", 40), toggle("d1", 50), timeout);
  equal([s.hits, s.omissions, s.commissions, s.unclickedItems], [0, 2, 0, 1]);
  equal(s.history.map(e => e.action), ["select", "select", "deselect", "deselect"]);
});
await test("interaction rate counts unique cells including corrected picks", () => {
  const s = score(start, toggle("t1", 51), toggle("t1", 52), toggle("t1", 53), timeout);
  equal([s.hits, s.interaction_rate, s.firstTargetSelectionMs[0].latencyMs], [1, 600, 31]);
  const corrected = score(start, toggle("t1", 51), toggle("t1", 52), toggle("d1", 53), toggle("d1", 54), timeout);
  equal([corrected.hits, corrected.commissions, corrected.interaction_rate], [0, 0, 1200]);
});
await test("timeout and exclusive deadline", () => {
  const s = score(start, toggle("t1", 119.99), ["timeout", 300]);
  equal([s.status, s.endMs, s.hits], ["completed", 120, 1]);
  rejects(() => score(start, toggle("t1", 120), timeout));
  rejects(() => score(start, ["timeout", 119]));
  rejects(() => score(start, timeout, toggle("t1", 121)));
});
await test("incomplete and interrupted blocks", () => {
  equal([score().status, score(start).omissions], ["incomplete", null]);
  const s = score(start, toggle("t1", 55), ["interruption", 60, { reason: "hidden" }]);
  equal([s.status, s.interruption, s.hits, s.omissions, s.interaction_rate], ["interrupted", "hidden", 1, null, null]);
});
await test("deterministic stimuli, quotas and balanced non-scoring colors", () => {
  const config = fixedProtocol.blocks[0].rounds[0];
  const board = makeBoard(config);
  equal(board, makeBoard(config));
  equal(JSON.stringify(board) === JSON.stringify(makeBoard({ ...config, seed: 100 })), false);
  for (const color of ["mint", "lilac"]) {
    const items = board.filter(item => item.color === color);
    equal([items.filter(item => item.target).length, items.filter(item => item.antennae === 2 && !item.striped).length,
      items.filter(item => item.antennae === 1 && item.striped).length,
      items.filter(item => item.antennae === 1 && !item.striped).length], [3, 4, 4, 1]);
  }
});
await test("logger clock, stable sequence and malformed event handling", () => {
  let now = 800;
  const log = createEventLog(() => now);
  log.record("block_start", "lumen");
  now += 10;
  log.record("toggle", "lumen", { itemId: "t1" });
  equal(log.snapshot().map(e => [e.seq, e.tMs]), [[1, 0], [2, 10]]);
  now--;
  rejects(() => log.record("timeout", "lumen"));
  rejects(() => score(start, toggle("missing", 50)));
});
async function loadGame(width = 1000, height = 700, mode = "") {
  const frame = document.querySelector("iframe");
  frame.width = width;
  frame.height = height;
  await new Promise(resolve => {
    frame.onload = resolve;
    frame.src = `../apps/task/${mode}`;
  });
  return frame;
}

function completePractice(get) {
  get("launch").click();
  equal(get("next").hidden, true);
  get("board").children[0].click();
  get("next").click();
  const correct = new Set(makeBoard(practice).filter(item => item.target).map(item => item.id));
  for (const cell of get("board").children) if (correct.has(cell.dataset.item)) cell.click();
  get("next").click();
  get("next").click();
  equal([...get("route").children].map(button => button.disabled), [false, true, true, true]);
}

function openBriefing(get, index, config = protocol) {
  const planet = config.blocks[index];
  get("route").children[index].click();
  equal(get("stage").textContent, planet.name);
  const ruleId = planet.ruleId ?? "two-striped";
  equal(get("detail").textContent.includes(rules[ruleId].text), true);
}

function completeRuleCheck(get, index) {
  const planet = protocol.blocks[index];
  get("next").click();
  equal(get("phase").textContent, "Unscored rule check");
  equal(get("instruction").textContent, rules[planet.ruleId].text);
  const choices = makeRuleCheck(planet.ruleId, planet.rounds[0].seed);
  get("board").children[choices.findIndex(item => !item.target)].click();
  equal(get("next").hidden, true);
  get("board").children[choices.findIndex(item => item.target)].click();
  equal(get("next").hidden, false);
}

function mockClock(win) {
  const now = win.performance.now.bind(win.performance);
  let advance = 0;
  win.performance.now = () => now() + advance;
  win.requestAnimationFrame = callback => win.setTimeout(() => callback(win.performance.now()), 0);
  return milliseconds => { advance += milliseconds; };
}

function waitFor(win, predicate, limit = 2000) {
  return new Promise((resolve, reject) => {
    let attempts = 0;
    const timer = win.setInterval(() => {
      if (predicate() || ++attempts >= limit / 10) {
        win.clearInterval(timer);
        if (predicate()) resolve();
        else reject(new Error("Browser state did not update"));
      }
    }, 10);
  });
}

async function downloadReport(frame) {
  const win = frame.contentWindow;
  const createUrl = win.URL.createObjectURL;
  const clickLink = win.HTMLAnchorElement.prototype.click;
  let blob;
  try {
    win.URL.createObjectURL = value => { blob = value; return createUrl.call(win.URL, value); };
    win.HTMLAnchorElement.prototype.click = () => {};
    frame.contentDocument.getElementById("download").click();
  } finally {
    win.URL.createObjectURL = createUrl;
    win.HTMLAnchorElement.prototype.click = clickLink;
  }
  return JSON.parse(await blob.text());
}

await test("playable flow from tutorial to interruption and restart", async () => {
  const frame = await loadGame();
  const doc = frame.contentDocument;
  const get = id => doc.getElementById(id);
  mockClock(frame.contentWindow);
  completePractice(get);
  openBriefing(get, 0);
  completeRuleCheck(get, 0);
  get("next").click();
  await new Promise(resolve => frame.contentWindow.requestAnimationFrame(resolve));
  const cell = get("board").children[0];
  equal(cell.disabled, false);
  cell.click();
  equal(cell.getAttribute("aria-pressed"), "true");
  cell.click();
  equal(cell.getAttribute("aria-pressed"), "false");
  get("stop").click();
  equal([get("stage").textContent, get("download").hidden], ["Rescue ended early", false]);
  const exported = await downloadReport(frame);
  equal(exported.events.map(event => event.type),
    ["session_start", "round_prepare", "round_start", "toggle", "toggle", "interruption", "session_end"]);
  captureParity("interrupted-live-browser-session", exported);
  equal(exported.status, "incomplete");
  equal(exported.schemaVersion, 3);
  const result = exported.report.blocks[0].rounds[0].score;
  equal([result.interaction_rate, "workSpeed" in result], [null, false]);
  equal(scoreSession(exported.protocol, exported.events), exported.report);
  get("restart").click();
  equal(get("home").hidden, false);
});
await test("all twelve layouts preserve quotas, balance positions and reproduce", () => {
  const forms = protocol.blocks.flatMap(block => block.rounds);
  const layouts = new Set();
  const targetCounts = new Array(24).fill(0);
  equal(forms.reduce((sum, round) => sum + round.durationMs, 0), 240000);
  for (const config of forms) {
    const board = makeBoard(config);
    equal(board, makeBoard(config));
    layouts.add(JSON.stringify(board));
    equal(board.length, 24);
    const rows = [0, 0, 0, 0];
    const quadrants = [0, 0, 0, 0];
    board.forEach((item, i) => {
      if (!item.target) return;
      targetCounts[i]++;
      const row = Math.floor(i / 6);
      rows[row]++;
      quadrants[2 * Number(row > 1) + Number(i % 6 > 2)]++;
    });
    equal(rows.sort(), [1, 1, 2, 2]);
    equal(quadrants.sort(), [1, 1, 2, 2]);
    for (const group of [item => item.shape, item => item.color, item => `${item.shape}/${item.color}`]) {
      const keys = new Set(board.map(group));
      equal(keys.size === 3 || keys.size === 6, true);
      for (const key of keys) {
        const items = board.filter(item => group(item) === key);
        equal(items.filter(item => item.target).length * 4, items.length);
      }
    }
    equal(new Set(board.map(item => item.shape)).size, 6);
    equal(new Set(board.map(item => item.color)).size, 3);
  }
  equal(layouts.size, 12);
  results.textContent += `Target-position frequency across twelve layouts: ${Math.min(...targetCounts)}–${Math.max(...targetCounts)}\n`;
});

await test("complete twelve-round session, optional pause and export aggregation", async () => {
  const frame = await loadGame();
  const win = frame.contentWindow;
  const get = id => frame.contentDocument.getElementById(id);
  const advance = mockClock(win);
  const liveMarkers = [];
  win.addEventListener("astro-rescue:anchor", event => liveMarkers.push(event.detail));
  completePractice(get);
  for (const [planetIndex, planet] of protocol.blocks.entries()) {
    openBriefing(get, planetIndex);
    equal(get("scene").dataset.planet, planet.id);
    equal(win.getComputedStyle(get("scene").querySelector(".flight-ship")).animationName, "approach-planet");
    completeRuleCheck(get, planetIndex);
    get("next").click();
    for (const [index, config] of planet.rounds.entries()) {
      await waitFor(win, () => get("board").childElementCount === 24 && !get("board").children[0].disabled);
      equal(get("timer").textContent, "20s");
      equal([get("scene").hidden, get("nova").hidden], [true, true]);
      equal(get("instruction").textContent, rules[config.ruleId].text);
      const board = makeBoard(config);
      get("board").children[board.findIndex(item => item.target)].click();
      advance(1000);
      await waitFor(win, () => get("timer").textContent === "19s");
      get("board").children[board.findIndex(item => !item.target)].click();
      advance(19025);
      await waitFor(win, () => ["Round complete", "Mission complete", "Rescue complete"].includes(get("stage").textContent));
      const final = planetIndex === 3 && index === 2;
      const cue = get("nova-dialogue").textContent;
      equal(cue.startsWith(`${planet.name}. Round ${index + 1} of 3 complete.`), true);
      equal(cue.includes("back in orbit"), final);
      equal(get("scene").dataset.scene, final ? "celebration" : "rescue");
      if (planetIndex === 0 && index === 0) {
        get("pause").click();
        equal(get("stage").textContent, "Rest in orbit");
        advance(3500);
      }
      if (!final) {
        const stale = get("next").onclick;
        get("next").click();
        stale();
      }
    }
  }
  const exported = await downloadReport(frame);
  const report = exported.report;
  equal(scoreSession(exported.protocol, exported.events), report);
  const extracted = extractBehaviorFeatures(exported);
  captureParity("full-varied-browser-session", exported);
  equal(extracted.session_id, exported.capture.sessionId);
  equal(exported.capture.protocolVersion, exported.protocol.version);
  equal(exported.capture.anchors.length, 40);
  equal(liveMarkers, exported.capture.anchors.map(anchor => ({
    ...anchor, sessionId: exported.capture.sessionId, protocolVersion: exported.protocol.version,
  })));
  equal(exported.events.every(event => event.sessionId === exported.capture.sessionId &&
    (event.type !== "toggle" || event.stimulusId === `${event.roundId}/${event.itemId}`)), true);
  for (const field of ["originMs", "unit", "domain"]) equal(Object.hasOwn(exported.capture.clock, field), true);
  equal([extracted.session.completed_rounds, extracted.session.scored_ms, extracted.session.metrics.hits,
    extracted.session.metrics.omissions, extracted.session.metrics.commissions, extracted.session.metrics.interaction_rate],
    [12, 240000, 12, 60, 12, 6]);
  equal(extracted.missions.map(mission => mission.rule_id),
    ["two-striped", "one-plain", "two-plain", "one-striped"]);
  equal([report.status, report.completedMissions, report.completedRounds, report.scoredMs,
    report.hits, report.omissions, report.commissions, report.interaction_rate],
    ["completed", 4, 12, 240000, 12, 60, 12, 6]);
  equal(report.pauses.length, 1);
  equal(report.selectionTiming.count, 12);
  equal(get("rounds").querySelectorAll("li").length, 12);
  const sections = [...get("rounds").querySelectorAll("details")];
  equal(sections.map(section => section.open), [false, false, false, false]);
  sections[3].querySelector("summary").click();
  equal(sections.map(section => section.open), [false, false, false, true]);
  const transitions = exported.presentationEvents;
  const starts = transitions.filter(event => event.type === "transition_start");
  equal(starts.filter(event => event.scene === "rescue").length, 11);
  equal(starts.filter(event => event.scene === "hyperspace").length, 3);
  equal(starts.filter(event => event.scene === "arrival").length, 4);
  equal(starts.at(-1).scene, "celebration");
  equal(transitions.some(event => exported.events.some((round, i) =>
    round.type === "round_start" && event.tMs > round.tMs
    && event.tMs < exported.events.slice(i + 1).find(end => end.type === "timeout").tMs)), false);
  const loggedRounds = exported.events.filter(event => event.roundId);
  equal(loggedRounds.every(event => event.ruleId === protocol.blocks.find(block => block.id === event.blockId).ruleId), true);
  const tampered = exported.events.map(event => event.type === "toggle" ? { ...event, ruleId: "wrong" } : event);
  rejects(() => scoreSession(exported.protocol, tampered));
  const unended = exported.events.slice(0, exported.events.findIndex(event => event.type === "round_start") + 1);
  const incomplete = { ...exported, status: "incomplete", events: unended,
    capture: { ...exported.capture, anchors: exported.capture.anchors.filter(anchor => anchor.eventSeq <= unended.length) } };
  captureParity("truncated-varied-browser-session", incomplete);
  equal(extractBehaviorFeatures(incomplete).session.incomplete_rounds, 1);
  rejects(() => extractBehaviorFeatures({ ...exported, capture: undefined }));
  const [anchor, ...remaining] = exported.capture.anchors;
  rejects(() => extractBehaviorFeatures({ ...exported, capture: { ...exported.capture,
    anchors: [{ ...anchor, browserMs: anchor.browserMs + 1 }, ...remaining] } }));
});

await test("long preparation, late deadline input and visibility interruption", async () => {
  const frame = await loadGame();
  const win = frame.contentWindow;
  const get = id => frame.contentDocument.getElementById(id);
  const advance = mockClock(win);
  completePractice(get);
  openBriefing(get, 0);
  completeRuleCheck(get, 0);
  let paint;
  win.requestAnimationFrame = callback => { paint = callback; };
  get("next").click();
  equal(get("board").hasAttribute("data-pending"), true);
  advance(700);
  paint(win.performance.now());
  equal(get("timer").textContent, "20s");
  advance(20120);
  get("board").children[0].click();
  equal(get("stage").textContent, "Round complete");
  get("next").click();
  paint(win.performance.now());
  Object.defineProperty(frame.contentDocument, "hidden", { configurable: true, value: true });
  frame.contentDocument.dispatchEvent(new win.Event("visibilitychange"));
  const { report } = await downloadReport(frame);
  const [first, second] = report.blocks[0].rounds;
  equal([report.completedRounds, first.score.hits, first.score.history.length, second.score.interruption], [1, 0, 0, "hidden"]);
  equal(first.score.timing.prepareToOnsetMs >= 700, true);
  equal(first.score.timing.timeoutLateMs >= 120, true);
  results.textContent += `Injected delay evidence: preparation ${first.score.timing.prepareToOnsetMs.toFixed(1)} ms, timeout ${first.score.timing.timeoutLateMs.toFixed(1)} ms late\n`;
});

await test("desktop, tablet and mobile align without horizontal overflow", async () => {
  for (const [width, height] of [[1024, 768], [1366, 768], [1920, 1080], [820, 1180], [390, 700], [320, 568], [667, 375]]) {
    const frame = await loadGame(width, height);
    const doc = frame.contentDocument;
    const get = id => doc.getElementById(id);
    mockClock(frame.contentWindow);
    const fits = () => {
      const size = doc.documentElement.scrollWidth;
      if (size > width) throw new Error(`${width}×${height} ${get("stage").textContent}: page width ${size}`);
    };
    fits();
    const compactAssistant = () => {
      const nova = get("nova").getBoundingClientRect();
      const toggle = get("nova-toggle");
      const robot = toggle.getBoundingClientRect();
      const text = get("nova-dialogue").getBoundingClientRect();
      const toolbar = get("nova").querySelector(".nova-toolbar").getBoundingClientRect();
      equal([toggle.getAttribute("aria-expanded"), toolbar.height], ["false", 0]);
      if (text.right >= robot.left || nova.width > 432 || robot.right > width) {
        throw new Error(`${width}×${height} ${get("stage").textContent}: subtitle and icon placement ${[text.right, robot.left, nova.width, robot.right]}`);
      }
      toggle.click();
      equal(toggle.getAttribute("aria-expanded"), "true");
      fits();
      const opened = get("nova").querySelector(".nova-toolbar").getBoundingClientRect();
      const currentSubtitle = get("nova-dialogue").getBoundingClientRect();
      if (opened.top < currentSubtitle.bottom || opened.right > width || opened.height <= 0) {
        throw new Error(`${width}×${height} ${get("stage").textContent}: settings placement ${[opened.top, currentSubtitle.bottom, opened.right, opened.height]}`);
      }
      get("nova-voice").focus();
      get("nova-voice").dispatchEvent(new frame.contentWindow.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      equal([get("nova-settings").hidden, toggle.getAttribute("aria-expanded"), doc.activeElement.id], [true, "false", toggle.id]);
    };
    compactAssistant();
    completePractice(get);
    fits();
    compactAssistant();
    openBriefing(get, 0);
    completeRuleCheck(get, 0);
    get("next").click();
    await waitFor(frame.contentWindow, () => get("board").childElementCount === 24 && !get("board").children[0].disabled);
    fits();
    equal(get("board").getBoundingClientRect().bottom <= height, true);
    equal(get("nova").hidden, true);
    get("stop").click();
    fits();
    equal(get("rounds").querySelectorAll(".result-card").length, 4);
    compactAssistant();
  }
});

await test("selection timing variability and rejected out-of-order sessions", () => {
  equal(score(start, toggle("t1", 30), toggle("t2", 50), timeout).selectionTiming,
    { count: 2, meanMs: 20, sdMs: Math.sqrt(200) });
  rejects(() => scoreSession(protocol, [
    { seq: 1, tMs: 0, type: "session_start" },
    { seq: 2, tMs: 1, type: "round_prepare", blockId: "aqua", roundId: "aqua-1" },
  ]));
});

await test("each planet independently scores its exact antenna and belly combination", () => {
  const combinations = [[2, true], [1, false], [2, false], [1, true]];
  protocol.blocks.forEach((planet, index) => {
    const [antennae, striped] = combinations[index];
    planet.rounds.forEach(config => {
      equal(config.ruleId, planet.ruleId);
      const board = makeBoard(config);
      const matching = board.filter(item => item.antennae === antennae && item.striped === striped);
      const others = board.filter(item => item.antennae !== antennae || item.striped !== striped);
      equal([matching.length, others.length], [6, 18]);
      equal(board.filter(item => item.target).map(item => item.id), matching.map(item => item.id));
      equal([others.filter(item => item.antennae === antennae).length,
        others.filter(item => item.striped === striped).length], [8, 8]);
      const events = [{ type: "block_start", tMs: 0, seq: 1 },
        ...[...matching, others[0]].map((item, i) => ({ type: "toggle", itemId: item.id, tMs: i + 1, seq: i + 2 })),
        { type: "timeout", tMs: 20000, seq: 9 }];
      const result = scoreBlock(board, config.durationMs, events);
      equal([result.hits, result.omissions, result.commissions, result.interaction_rate], [6, 0, 1, 21]);
    });
  });
});

await test("fixed-rule comparison completes all twelve rounds and replays its export", async () => {
  const frame = await loadGame(1000, 700, "?mode=fixed");
  const win = frame.contentWindow;
  const get = id => frame.contentDocument.getElementById(id);
  const advance = mockClock(win);
  completePractice(get);
  for (const [index, planet] of fixedProtocol.blocks.entries()) {
    openBriefing(get, index, fixedProtocol);
    if (index === 0) {
      get("next").click();
      get("board").children[makeRuleCheck("two-striped", planet.rounds[0].seed)
        .findIndex(item => item.target)].click();
    }
    get("next").click();
    for (const config of planet.rounds) {
      await waitFor(win, () => get("board").childElementCount === 24 && !get("board").children[0].disabled);
      equal(get("instruction").textContent, rules["two-striped"].text);
      const board = makeBoard(config);
      board.forEach((item, i) => { if (item.target) get("board").children[i].click(); });
      get("board").children[board.findIndex(item => !item.target)].click();
      advance(config.durationMs + 25);
      await waitFor(win, () => ["Round complete", "Mission complete", "Rescue complete"].includes(get("stage").textContent));
      if (get("stage").textContent !== "Rescue complete") get("next").click();
    }
  }
  const exported = await downloadReport(frame);
  equal([exported.schemaVersion, exported.protocol.version], [2, "astro-rescue-0.2"]);
  equal(scoreSession(exported.protocol, exported.events), exported.report);
  captureParity("full-fixed-browser-session", exported);
  const { session } = extractBehaviorFeatures(exported);
  equal([session.completed_rounds, session.scored_ms, session.metrics.hits, session.metrics.omissions,
    session.metrics.commissions, session.metrics.interaction_rate], [12, 240000, 72, 0, 12, 21]);
  equal(fixedProtocol.blocks.flatMap(block => block.rounds).every(config => {
    const board = makeBoard(config);
    return board.filter(item => item.target).length === 6 && board.every(item =>
      item.target === (item.antennae === 2 && item.striped) && !item.shape);
  }), true);
});

await test("playthrough identifiers and clock origins are isolated across captures", () => {
  let tick = 110;
  const bus = new EventTarget();
  const browser = { performance: { now: () => tick }, crypto, CustomEvent,
    queueMicrotask: callback => callback(), dispatchEvent: event => bus.dispatchEvent(event) };
  const first = createSessionCapture(protocol.version, browser);
  tick = 121;
  const started = first.record("session_start", null);
  equal(started.tMs, 11);
  equal(first.capture().anchors[0].browserMs, 121);
  const second = createSessionCapture(protocol.version, browser);
  equal(first.sessionId === second.sessionId, false);
  equal([second.capture().clock.originMs, second.snapshot().length], [121, 0]);
});

async function loadImmersion() {
  const frame = await loadGame();
  return { frame, get: id => frame.contentDocument.getElementById(id), win: frame.contentWindow };
}

await test("NOVA voice preference, replay, mute, stale callbacks and text fallback", async () => {
  const { createImmersion } = await import("../apps/task/immersion.js");
  const doc = new DOMParser().parseFromString(
    await (await fetch("../apps/task/")).text(), "text/html",
  );
  Object.defineProperty(doc, "hidden", { value: false });
  const calls = [];
  const voices = [{ lang: "en-US", name: "Default", localService: true, default: true },
    { lang: "en-GB", name: "Natural English" }];
  const fake = { performance, matchMedia: () => ({ matches: false, addEventListener() {} }),
    setTimeout: window.setTimeout.bind(window), clearTimeout: window.clearTimeout.bind(window),
    clearInterval: window.clearInterval.bind(window),
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
    speechSynthesis: { getVoices: () => voices, speak: item => calls.push(item), cancel() {} } };
  const guide = createImmersion(doc, fake, () => {});
  const get = id => doc.getElementById(id);
  guide.show({ location: "home", text: "Welcome, explorer!" });
  equal(get("nova-dialogue").textContent, "Welcome, explorer!");
  equal(calls.length, 0);
  get("nova-voice").click();
  equal(calls[0].voice.name, "Default");
  calls[0].onstart();
  equal(get("nova").hasAttribute("data-speaking"), true);
  get("nova-replay").click();
  await waitFor(window, () => calls.length === 2);
  calls[1].onerror({ error: "not-allowed" });
  equal(get("nova-status").hidden, false);
  get("nova-mute").click();
  equal(get("nova-replay").disabled, true);
  guide.show({ location: "scored", text: "" });
  calls[0].onstart();
  equal([calls.length, get("nova").hidden, get("nova").hasAttribute("data-speaking")], [2, true, false]);
  const fallbackDoc = new DOMParser().parseFromString(
    await (await fetch("../apps/task/")).text(), "text/html",
  );
  createImmersion(fallbackDoc, { ...fake, speechSynthesis: undefined }, () => {})
    .show({ location: "home", text: "Read this mission." });
  equal(fallbackDoc.getElementById("nova-dialogue").textContent, "Read this mission.");
  equal(fallbackDoc.getElementById("nova-status").hidden, false);
});

await test("speech queue drains, recovers from a missing start and drops stale cues", async () => {
  const { createNarration } = await import("../apps/task/narration.js");
  let now = 0, key = 0, blockedUntil = 0;
  const timers = new Map(), calls = [], statuses = [];
  const local = { name: "Local", lang: "en-US", localService: true };
  const online = { name: "Natural Online", lang: "en-US", localService: false };
  let voices = [];
  const synth = {
    get speaking() { return now < blockedUntil; },
    get pending() { return false; },
    getVoices() { return voices; },
    cancel() { blockedUntil = now + 100; },
    speak(utterance) {
      if (this.speaking) throw new Error("Native cancellation still draining");
      calls.push(utterance);
    },
  };
  const win = { performance: { now: () => now }, speechSynthesis: synth,
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
    setTimeout(callback, delay) { timers.set(++key, { callback, at: now + delay }); return key; },
    clearTimeout(id) { timers.delete(id); } };
  function tick(ms) {
    const end = now + ms;
    while (timers.size) {
      const [id, timer] = [...timers.entries()].sort((a, b) => a[1].at - b[1].at)[0];
      if (timer.at > end) break;
      now = timer.at;
      timers.delete(id);
      timer.callback();
    }
    now = end;
  }
  const voice = createNarration(win, { onSpeaking() {}, onStatus: value => statuses.push(value) });
  voice.announce("Welcome");
  equal(calls[0].voice, undefined);
  voices = [online, local];
  voice.announce("Round one");
  voice.stop();
  voice.announce("Round two");
  tick(100);
  equal(calls.length, 1);
  tick(50);
  equal([calls[1].text, calls[1].voice.name], ["Round two", "Local"]);
  // The browser accepts a request but emits no start or completion callback.
  tick(4650);
  equal([calls[2].text, calls[2].voice], ["Round two", undefined]);
  calls[2].onstart();
  calls[2].onend();
  voice.announce("Round three");
  equal(calls[3].text, "Round three");
  calls[3].onstart();
  calls[3].onerror({ error: "interrupted" });
  tick(75);
  equal([calls[4].text, calls[4].voice], ["Round three", undefined]);
  calls[3].onend();  // Stale provider completion cannot end the fallback.
  calls[4].onstart();
  calls[4].onboundary();
  calls[4].onend();
  equal(statuses.at(-1), "");
  voice.stop();
});

await test("audio opt-in, mute and scored-round silence", async () => {
  const { createImmersion } = await import("../apps/task/immersion.js");
  const doc = new DOMParser().parseFromString(
    await (await fetch("../apps/task/")).text(), "text/html",
  );
  Object.defineProperty(doc, "hidden", { value: false });
  let audio, starts = 0, stops = 0;
  const gain = () => ({ value: 0, setValueAtTime() {}, linearRampToValueAtTime() {} });
  const node = { connect(other) { return other; }, disconnect() {} };
  class TestAudio {
    constructor() { audio = this; this.currentTime = 0; }
    createGain() { const result = { ...node, gain: gain() }; this.master ??= result; return result; }
    createOscillator() {
      return { ...node, frequency: {}, start() { starts++; }, stop(at) { if (at === undefined) stops++; } };
    }
    resume() { return Promise.resolve(); }
  }
  const guide = createImmersion(doc, { AudioContext: TestAudio,
    setInterval: window.setInterval.bind(window), clearInterval: window.clearInterval.bind(window),
    setTimeout: window.setTimeout.bind(window), clearTimeout: window.clearTimeout.bind(window),
    matchMedia: () => ({ matches: false, addEventListener() {} }) }, () => {});
  guide.show({ text: "Ready?" });
  equal(starts, 0);
  doc.getElementById("nova-sound").click();
  equal(starts, 3);
  doc.getElementById("nova-mute").click();
  equal([audio.master.gain.value, stops], [0, 3]);
  doc.getElementById("nova-mute").click();
  guide.show({ location: "scored", text: "" });
  equal([starts, audio.master.gain.value, stops], [6, 0, 6]);
});

await test("skip and reduced motion preserve the full scored window", async () => {
  const { frame, get, win } = await loadImmersion();
  const advance = mockClock(win);
  completePractice(get);
  openBriefing(get, 0);
  equal(get("scene").hasAttribute("data-playing"), true);
  get("nova-skip").click();
  equal(get("scene").hidden, true);
  get("nova-motion").click();
  equal(frame.contentDocument.documentElement.hasAttribute("data-reduced-motion"), true);
  completeRuleCheck(get, 0);
  get("next").click();
  await waitFor(win, () => get("board").childElementCount === 24 && !get("board").children[0].disabled);
  equal([get("scene").hidden, get("nova").hidden, get("timer").textContent], [true, true, "20s"]);
  advance(20050);
  await waitFor(win, () => get("stage").textContent === "Round complete");
  equal(get("scene").hasAttribute("data-playing"), false);
  get("pause").click();
  advance(750);
  get("stop").click();
  const exported = await downloadReport(frame);
  const [round] = exported.report.blocks[0].rounds;
  equal(round.score.endMs - round.score.startMs, 20000);
  equal(round.score.hits, 0);
  equal(exported.presentationEvents.some(event => event.scene === "arrival" && event.reason === "skipped"), true);
  equal(exported.presentationEvents.some(event => event.scene === "rescue" && event.reason === "reduced_motion"), true);
  equal(exported.report.pauses.length, 1);
});

function featureFixture(fixed = false) {
  const manifest = fixed ? fixedProtocol : protocol;
  const [mission] = manifest.blocks;
  const [first, second] = mission.rounds;
  const board = makeBoard(first);
  const [a, b, c] = board.filter(item => item.target);
  const wrong = board.find(item => !item.target);
  const scoped = config => ({ roundId: config.id, ...(config.ruleId ? { ruleId: config.ruleId } : {}) });
  const events = [];
  function event(type, tMs, config, details) {
    events.push({ seq: events.length + 1, type, tMs, blockId: config ? mission.id : null,
      ...(config ? scoped(config) : {}), ...details });
  }
  event("session_start", 0);
  event("round_prepare", 5, first);
  event("round_start", 10, first, { frameTMs: 8 });
  for (const [item, time] of [[a, 100], [b, 300], [c, 500], [c, 600], [wrong, 700]]) {
    event("toggle", 10 + time, first, { itemId: item.id, inputTMs: time + 9 });
  }
  event("timeout", 20015, first);
  event("pause", 20020);
  event("resume", 20820);
  event("round_prepare", 20830, second);
  event("round_start", 20840, second);
  event("toggle", 20850, second, { itemId: makeBoard(second).find(item => item.target).id });
  event("interruption", 20860, second, { reason: "hidden" });
  event("session_end", 20861, undefined, { status: "incomplete" });
  return { schemaVersion: fixed ? 2 : 3, purpose: "synthetic_demo", status: "incomplete", protocol: manifest, events };
}

await test("behaviour features match counted events and keep interrupted rounds out of pooled metrics", () => {
  const raw = featureFixture();
  const features = extractBehaviorFeatures(raw);
  captureParity("partial-varied-session", raw);
  const { session, missions: [lumen, aqua] } = features;
  equal([session.status, session.completed_rounds, session.interrupted_rounds, session.not_started_rounds,
    session.planned_ms, session.scored_ms], ["incomplete", 1, 1, 10, 240000, 20000]);
  equal(session.breaks, { closed: 1, open: 0, closed_ms: 800 });
  equal(session.metrics, lumen.metrics);
  equal(aqua.metrics, null);
  equal([lumen.rounds[1].metrics, lumen.rounds[1].quality.observed_toggles, lumen.rounds[1].quality.interruption,
    lumen.rounds[2].quality.observed_toggles], [null, 1, "hidden", null]);
  const m = session.metrics;
  equal([m.targets, m.distractors, m.hits, m.omissions, m.commissions, m.correct_rejections,
    m.distinct_cells, m.selections, m.deselections, m.interaction_rate], [6, 18, 2, 4, 1, 17, 4, 4, 1, 12]);
  equal([m.hit_rate, m.omission_rate, m.commission_rate, m.selection_precision], [2 / 6, 4 / 6, 1 / 18, 2 / 3]);
  equal(m.first_target_selection, { count: 3, mean_ms: 300, median_ms: 300, iqr_ms: 200, sample_sd_ms: 200 });
  equal(m.first_interaction.mean_ms, 100);
  equal(lumen.rounds[0].quality, { grid_onset_logged: true, interruption: null, observed_toggles: 5,
    prepare_to_onset_ms: 5, frame_to_onset_ms: 2, timeout_late_ms: 5, input_timestamp_count: 5 });
  equal(extractBehaviorFeatures(JSON.parse(JSON.stringify(raw))), features);
});

await test("behaviour features replay fixed logs, ignore derived totals and validate the source", () => {
  const raw = featureFixture(true);
  const result = extractBehaviorFeatures(raw);
  captureParity("partial-fixed-session", raw);
  equal(result.missions.map(mission => mission.rule_id), Array(4).fill("two-striped"));
  equal(extractBehaviorFeatures({ ...raw, report: { hits: 9999 }, presentationEvents: [{ tMs: 123 }] }), result);
  rejects(() => extractBehaviorFeatures({ ...raw, schemaVersion: 1 }));
  rejects(() => extractBehaviorFeatures({ ...raw, status: "completed" }));
  rejects(() => extractBehaviorFeatures({ ...raw, events: raw.events.map(event =>
    event.type === "toggle" ? { ...event, itemId: "missing" } : event) }));
  const varied = featureFixture();
  rejects(() => extractBehaviorFeatures({ ...varied, protocol: { ...varied.protocol, rules: {
    ...varied.protocol.rules, "two-striped": { ...varied.protocol.rules["two-striped"], striped: false },
  } } }));
});

await test("behaviour features distinguish a completed zero-response round from no usable coverage", () => {
  const raw = featureFixture();
  const completed = raw.events.slice(0, 9).filter(event => event.type !== "toggle")
    .map((event, i) => ({ ...event, seq: i + 1 }));
  const result = extractBehaviorFeatures({ ...raw, events: completed });
  captureParity("completed-round-without-response", { ...raw, events: completed });
  equal([result.session.completed_rounds, result.session.metrics.omissions, result.session.metrics.interaction_rate,
    result.session.metrics.selection_precision, result.session.metrics.first_target_selection.median_ms],
    [1, 6, 0, null, null]);
  const empty = extractBehaviorFeatures({ ...raw, events: [] });
  captureParity("no-recorded-rounds", { ...raw, events: [] });
  equal([empty.session.completed_rounds, empty.session.metrics, empty.session.not_started_rounds], [0, null, 12]);
});

await test("local feature extractor opens and downloads valid results, then clears stale output on error", async () => {
  const frame = await loadGame(1000, 700);
  await new Promise(resolve => {
    frame.onload = resolve;
    frame.src = "../apps/task/analysis/";
  });
  const win = frame.contentWindow;
  const get = id => frame.contentDocument.getElementById(id);
  const choose = contents => {
    const transfer = new win.DataTransfer();
    transfer.items.add(new win.File([contents], "demo.json", { type: "application/json" }));
    get("demo-log").files = transfer.files;
    get("demo-log").dispatchEvent(new win.Event("change"));
  };
  choose(JSON.stringify(featureFixture()));
  await waitFor(win, () => !get("save-features").disabled);
  equal(JSON.parse(get("feature-preview").textContent).feature_schema, "astro-rescue-behavior-1");
  const original = win.HTMLAnchorElement.prototype.click;
  let filename;
  try {
    win.HTMLAnchorElement.prototype.click = function () { filename = this.download; };
    get("save-features").click();
  } finally {
    win.HTMLAnchorElement.prototype.click = original;
  }
  equal(filename, "astro-rescue-features.json");
  choose("invalid JSON");
  await waitFor(win, () => get("extractor-status").textContent.includes("not valid JSON"));
  equal([get("save-features").disabled, get("feature-output").hidden], [true, true]);
});

if (new URLSearchParams(location.search).has("timing")) {
  await test("wall-clock browser timing sample", async () => {
    const frame = await loadGame();
    const win = frame.contentWindow;
    const get = id => frame.contentDocument.getElementById(id);
    completePractice(get);
    openBriefing(get, 0);
    completeRuleCheck(get, 0);
    get("next").click();
    await waitFor(win, () => get("board").childElementCount === 24 && !get("board").children[0].disabled);
    const rounds = [];
    for (let r = 0; r < 3; r++) {
      await waitFor(win, () => get("board").childElementCount === 24 && !get("board").children[0].disabled);
      const samples = [Number.parseInt(get("timer").textContent)];
      for (let i = 0; i < 4; i++) {
        await new Promise(resolve => win.setTimeout(resolve, 420));
        get("board").children[i].click();
        samples.push(Number.parseInt(get("timer").textContent));
      }
      equal(samples[0], 20);
      equal(samples.every((value, i) => i === 0 || value <= samples[i - 1]), true);
      rounds.push(samples);
      await waitFor(win, () => ["Round complete", "Mission complete"].includes(get("stage").textContent), 25000);
      if (r < 2) get("next").click();
    }
    get("stop").click();
    const { report } = await downloadReport(frame);
    for (const [index, round] of report.blocks[0].rounds.entries()) {
      equal(round.score.endMs - round.score.startMs, 20000);
      equal(round.score.timing.inputQueueMs.count, 4);
      results.textContent += JSON.stringify({ timingRound: index + 1, countdown: rounds[index], ...round.score.timing }) + "\n";
    }
  });
}

if (new URLSearchParams(location.search).has("voice-native")) {
  await test("native narration through tutorial, all twelve rounds, break and final debrief", async () => {
    const frame = await loadGame(1366, 768);
    const win = frame.contentWindow;
    const get = id => frame.contentDocument.getElementById(id);
    const real = new URLSearchParams(location.search).has("real-clock");
    const advance = real ? null : mockClock(win);
    const synth = win.speechSynthesis;
    const trace = [];
    const speechDuringGrid = [];
    const markScored = (name, text) => {
      if (get("board").children.length && !get("board").hasAttribute("data-pending") &&
          win.document.documentElement.hasAttribute("data-scored")) speechDuringGrid.push({ name, text });
    };
    const originalSpeak = synth.speak.bind(synth);
    synth.speak = utterance => {
      const entry = { text: utterance.text, voice: utterance.voice?.name, local: utterance.voice?.localService, events: [] };
      trace.push(entry);
      markScored("request", utterance.text);
      for (const name of ["start", "boundary", "end", "error"]) {
        utterance.addEventListener(name, event => {
          entry.events.push(event.error ?? name);
          if (name === "start" || name === "boundary") markScored(name, utterance.text);
        });
      }
      originalSpeak(utterance);
    };
    const clickToRun = document.createElement("button");
    clickToRun.id = "run-native-voice";
    clickToRun.textContent = "Run native voice regression";
    results.before(clickToRun);
    await new Promise(resolve => {
      clickToRun.onclick = () => {
        clickToRun.remove();
        get("nova-voice").click();
        resolve();
      };
    });
    const spoken = [];
    async function hear(label, match) {
      try {
        await waitFor(win, () => trace.some(entry => match.test(entry.text) && entry.events.includes("boundary")), 15000);
      } catch {
        throw new Error(`${label} had no native word boundary. ${JSON.stringify(trace.slice(-4))}`);
      }
      spoken.push(label);
    }
    await hear("Welcome", /Hi, explorer/);
    get("launch").click();
    await hear("Tutorial", /Let’s practice/);
    get("board").children[0].click();
    get("next").click();
    await hear("Practice", /Take your time/);
    const practiceTargets = makeBoard(practice).filter(item => item.target);
    practiceTargets.forEach(item => get("board").querySelector(`[data-item="${item.id}"]`).click());
    get("next").click();
    get("next").click();
    for (const [planetIndex, planet] of protocol.blocks.entries()) {
      openBriefing(get, planetIndex);
      await hear(planet.name, new RegExp(planet.briefing.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
      completeRuleCheck(get, planetIndex);
      get("next").click();
      for (const [index, config] of planet.rounds.entries()) {
        await waitFor(win, () => get("board").childElementCount === 24 && !get("board").children[0].disabled);
        const traceBefore = trace.length;
        await waitFor(win, () => !synth.speaking && !synth.pending);
        equal(get("nova").hidden, true);
        equal(get("nova-voice").getAttribute("aria-pressed"), "true");
        equal(get("nova-mute").getAttribute("aria-pressed"), "false");
        equal(trace.length, traceBefore);
        if (advance) advance(config.durationMs + 30);
        await waitFor(win, () => ["Round complete", "Mission complete", "Rescue complete"].includes(get("stage").textContent), 25000);
        const expectedLead = `${planet.name}. Round ${index + 1} of 3 complete.`;
        const final = planetIndex === 3 && index === 2;
        equal(get("nova-dialogue").textContent.startsWith(expectedLead), true);
        equal(get("nova-dialogue").textContent.includes("back in orbit"), final);
        try {
          await waitFor(win, () => trace.slice(traceBefore).some(entry =>
            entry.text.startsWith(expectedLead) && entry.events.includes("boundary")), 15000);
        } catch {
          throw new Error(`${planet.name} round ${index + 1} had no native word boundary. ${JSON.stringify(trace.slice(traceBefore))}`);
        }
        equal(trace.slice(traceBefore).every(entry => entry.text.startsWith(expectedLead)), true);
        equal(trace.some(entry => entry.text.includes("back in orbit")), final);
        spoken.push(`${planet.name} round ${index + 1}`);
        if (planetIndex === 0 && index === 1) {
          get("pause").click();
          await hear("Break", /Rest your eyes/);
        }
        if (get("stage").textContent !== "Rescue complete") get("next").click();
      }
    }
    await waitFor(win, () => trace.at(-1)?.events.includes("end"), 12000);
    equal(get("nova-replay").disabled, false);
    const prior = trace.length;
    get("nova-replay").click();
    await waitFor(win, () => trace.length > prior && trace.at(-1).events.includes("end"), 12000);
    const { report } = await downloadReport(frame);
    equal([report.completedMissions, report.completedRounds, report.scoredMs], [4, 12, 240000]);
    equal(speechDuringGrid, []);
    results.textContent += `NATIVE ${JSON.stringify({ spoken, replay: true, voices: [...new Set(trace.map(item => item.voice))],
      attempts: trace.length, speechDuringGrid: speechDuringGrid.length,
      errors: trace.flatMap(item => item.events.filter(event => !["start", "boundary", "end", "interrupted", "canceled"].includes(event))),
      realClock: real })}\n`;
  });
}

results.textContent += `${passed} passed, ${failures} failed`;
results.dataset.status = failures ? "failed" : "passed";
