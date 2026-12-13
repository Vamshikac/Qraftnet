import { makeBoard, practice, protocol } from "../apps/task/protocol.js";
import { scoreBlock } from "../apps/task/scoring.js";
import { createEventLog } from "../apps/task/event-log.js";

const results = document.querySelector("#results");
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
  const config = protocol.blocks[0];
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
async function loadGame() {
  const frame = document.querySelector("iframe");
  await new Promise(resolve => {
    frame.onload = resolve;
    frame.src = "../apps/task/";
  });
  return frame;
}

await test("playable flow from tutorial to interruption and restart", async () => {
  const frame = await loadGame();
  const doc = frame.contentDocument;
  const get = id => doc.getElementById(id);
  get("launch").click();
  equal(get("next").hidden, true);
  get("board").children[0].click();
  get("next").click();
  const correct = new Set(makeBoard(practice).filter(item => item.target).map(item => item.id));
  for (const cell of get("board").children) if (correct.has(cell.dataset.item)) cell.click();
  get("next").click();
  get("next").click();
  get("next").click();
  await new Promise(resolve => frame.contentWindow.requestAnimationFrame(resolve));
  const cell = get("board").children[0];
  equal(cell.disabled, false);
  cell.click();
  equal(cell.getAttribute("aria-pressed"), "true");
  cell.click();
  equal(cell.getAttribute("aria-pressed"), "false");
  get("stop").click();
  equal([get("stage").textContent, get("download").hidden], ["Search interrupted", false]);
  const win = frame.contentWindow;
  const createUrl = win.URL.createObjectURL;
  const clickLink = win.HTMLAnchorElement.prototype.click;
  let blob;
  try {
    win.URL.createObjectURL = value => { blob = value; return createUrl.call(win.URL, value); };
    win.HTMLAnchorElement.prototype.click = () => {};
    get("download").click();
  } finally {
    win.URL.createObjectURL = createUrl;
    win.HTMLAnchorElement.prototype.click = clickLink;
  }
  const exported = JSON.parse(await blob.text());
  const config = exported.protocol.blocks[0];
  equal(exported.events.map(event => event.type), ["block_start", "toggle", "toggle", "interruption"]);
  equal(exported.status, "incomplete");
  equal([exported.blocks[0].score.interaction_rate, "workSpeed" in exported.blocks[0].score], [null, false]);
  equal(scoreBlock(makeBoard(config), config.durationMs, exported.events), exported.blocks[0].score);
  get("restart").click();
  equal(get("home").hidden, false);
});
await test("timed block auto-completion after the full user flow", async () => {
  const frame = await loadGame();
  const win = frame.contentWindow;
  const doc = frame.contentDocument;
  const get = id => doc.getElementById(id);
  const clock = win.performance;
  const originalNow = clock.now.bind(clock);
  let advance = 0;
  clock.now = () => originalNow() + advance;
  // Simulate a frame boundary alongside the test clock. Headless Chromium can
  // suppress another real frame while advancing its virtual-time budget.
  win.requestAnimationFrame = callback => win.setTimeout(() => callback(clock.now()), 0);
  get("launch").click();
  get("board").children[0].click();
  get("next").click();
  const targets = makeBoard(practice).filter(item => item.target);
  for (const target of targets) doc.querySelector(`[data-item="${target.id}"]`).click();
  get("next").click();
  get("next").click();
  get("next").click();
  await new Promise(resolve => win.requestAnimationFrame(resolve));
  equal(get("board").children[0].disabled, false);
  advance = protocol.blocks[0].durationMs;
  await new Promise((resolve, reject) => {
    const observer = new MutationObserver(() => {
      if (get("stage").textContent === "Search complete") {
        clearTimeout(guard);
        observer.disconnect();
        resolve();
      }
    });
    observer.observe(get("stage"), { childList: true });
    const guard = setTimeout(() => {
      observer.disconnect();
      reject(new Error(`Timed block did not complete: ${get("stage").textContent}, ${get("detail").textContent}`));
    }, 5000);
  });
  equal([...get("summary").querySelectorAll("dd")].map(e => e.textContent), ["0", "6", "0", "0.0"]);
  equal(get("summary").querySelector("dt:last-of-type").textContent, "Interaction rate (items/min)");
});

results.textContent += `${passed} passed, ${failures} failed`;
results.dataset.status = failures ? "failed" : "passed";
