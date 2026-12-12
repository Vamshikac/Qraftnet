import { makeBoard, makeRuleCheck, practice, protocol } from "/game/protocol.js";
import { mapAnchors, webcamSummary } from "/integration/session.js";

const results = document.getElementById("results");
const demoFrame = document.querySelector("iframe");
const options = new URLSearchParams(location.search);
const realClock = options.has("real-clock");

function check(condition, message) {
  if (!condition) throw new Error(message);
}

async function waitFor(predicate, message, limit = 5000) {
  const deadline = performance.now() + limit;
  do {
    const value = predicate();
    if (value) return value;
    await new Promise(resolve => setTimeout(resolve, 25));
  } while (performance.now() < deadline);
  throw new Error(message);
}

async function eeg(path, body) {
  const response = await fetch(`/api/eeg/v1/${path}`, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  check(response.ok, `Unexpected simulator status ${response.status}`);
  return response.json();
}

function practiceToRoute(get) {
  get("launch").click();
  get("board").children[0].click();
  get("next").click();
  const targets = new Set(makeBoard(practice).filter(item => item.target).map(item => item.id));
  for (const cell of get("board").children) if (targets.has(cell.dataset.item)) cell.click();
  get("next").click();
  get("next").click();
}

function startPlanet(get, index, planet) {
  get("route").children[index].click();
  get("next").click();
  const test = makeRuleCheck(planet.ruleId, planet.rounds[0].seed);
  get("board").children[test.findIndex(item => item.target)].click();
  get("next").click();
}

async function verify() {
  const demo = demoFrame.contentWindow;
  const game = await waitFor(() => {
    const frame = demo.document.getElementById("game");
    return frame?.contentDocument?.readyState === "complete"
      && frame.contentDocument.getElementById("launch")?.onclick && frame.contentWindow;
  }, "The game did not load.");
  const get = id => game.document.getElementById(id);
  const monitor = id => demo.document.getElementById(id);
  const now = game.performance.now.bind(game.performance);
  let elapsed = 0;
  if (!realClock) game.performance.now = () => now() + elapsed;
  let emitted = null;
  let startedId = null;
  demo.addEventListener("qraftnet:session-start", event => { startedId = event.detail.session_id; });
  demo.addEventListener("qraftnet:session-summary", event => { emitted = event.detail; });

  practiceToRoute(get);
  await waitFor(() => monitor("status").textContent.includes("acquisition started"),
                "Game start did not start EEG.");
  const active = await eeg("state");
  check(active.session.status === "running" && active.session.planned_duration_s === 420, "EEG not running for the game.");
  check(active.session.id === startedId && startedId === demo.qraftnetDemo.activeSessionId(),
        "The website bridge did not expose the active game ID.");
  if (!realClock) await new Promise(resolve => setTimeout(resolve, 7500));
  for (const [planetIndex, planet] of protocol.blocks.entries()) {
    startPlanet(get, planetIndex, planet);
    for (const round of planet.rounds) {
      await waitFor(() => get("board").children.length === 24 && !get("board").children[0].disabled,
                    "Scored grid failed to open.");
      const target = makeBoard(round).findIndex(item => item.target);
      get("board").children[target].click();
      elapsed += round.durationMs + 30;
      await waitFor(() => ["Round complete", "Mission complete", "Rescue complete"].includes(get("stage").textContent),
                    "Round did not reach the debrief.", 25000);
      if (get("stage").textContent !== "Rescue complete") get("next").click();
    }
  }
  const summary = await waitFor(() => demo.qraftnetDemo.latestSummary(), "No final session summary.", 15000);
  const { behaviour, eeg: observation, webcam } = summary.modalities;
  check(summary.session_id === active.session.id && summary.session_id === observation.state.session.id,
        "Game and EEG IDs differ.");
  check(emitted?.session_id === summary.session_id, "Summary event did not fire.");
  check(summary.schema === "qraftnet-demo-session-v1" && summary.status === "completed", "Wrong summary schema or status.");
  check(behaviour.features.session.completed_rounds === 12 && behaviour.features.session.scored_ms === 240000,
        "The game did not preserve all scored windows.");
  check(behaviour.features.session.metrics.hits === 12, "Raw event replay did not preserve selections.");
  check(observation.availability === "available" && observation.state.quality.valid_windows > 0
          && !observation.state.quality.provisional && observation.state.feature_available,
        "Final EEG quality/features were not produced.");
  check(observation.state.session.status === "stopped", "The final game event did not stop acquisition.");
  check(webcam.availability === "unavailable" && !("metrics" in webcam), "Unexpected webcam observations.");
  check(!summary.prediction.available && !("probability" in summary.prediction), "A prediction was generated.");
  check(summary.timing.game_anchors.length === 38, "Game anchors were lost.");
  if (realClock) {
    check(summary.timing.status === "estimated_software_clock_mapping"
            && summary.timing.game_anchors.every(item => Number.isFinite(item.estimated_acquisition_s)),
          "Game anchors were not mapped.");
    const starts = summary.timing.game_anchors.filter(anchor => anchor.eventType === "round_start");
    check(starts.every(anchor => anchor.schedule_relation === "within_schedule"),
          "A real-clock round onset fell outside the EEG schedule.");
  } else {
    check(summary.timing.status === "inconsistent_clock_probes",
          "Accelerated game clocks should not be mapped to real acquisition time.");
  }
  check(!monitor("download").disabled && JSON.parse(monitor("summary").textContent).session_id === summary.session_id,
        "The final summary is not available for display or download.");
  check(demo.qraftnetDemo.activeSessionId() === null, "A finalized ID is still marked as active.");
  let blob;
  const makeUrl = demo.URL.createObjectURL;
  const clickLink = demo.HTMLAnchorElement.prototype.click;
  try {
    demo.URL.createObjectURL = data => { blob = data; return makeUrl.call(demo.URL, data); };
    demo.HTMLAnchorElement.prototype.click = () => {};
    monitor("download").click();
  } finally {
    demo.URL.createObjectURL = makeUrl;
    demo.HTMLAnchorElement.prototype.click = clickLink;
  }
  check(blob && JSON.parse(await blob.text()).session_id === summary.session_id, "Summary download payload differs.");
  results.textContent += `PASS complete game · 12 rounds · ${observation.state.quality.valid_windows} usable EEG windows · ${summary.timing.game_anchors.length} anchors · timing=${summary.timing.status} · realClock=${realClock}\n`;

  // A separate acquisition deliberately occupies the simulator. The game must not stop it.
  get("restart").click();
  let foreign;
  if (options.has("archive-busy")) {
    const { recordings } = await eeg("replay-catalog");
    check(recordings.length > 0, "Archived-busy check requires a local replay catalog.");
    foreign = await eeg("replay", { recording_id: recordings[0].id });
    check(foreign.source.kind === "balladeer_lossless_replay", "Foreign source is not archived replay.");
  } else {
    foreign = await eeg("start", { duration_s: 20 });
  }
  try {
    practiceToRoute(get);
    await waitFor(() => monitor("status").textContent.includes("EEG unavailable"),
                  "An occupied simulator was not reported unavailable.");
    demo.qraftnetDemo.submitWebcamSummary({ schema: "qraftnet-webcam-summary-v1",
      session_id: demo.qraftnetDemo.activeSessionId(), metrics: [] });
    get("stop").click();
    const stopped = await waitFor(() => demo.qraftnetDemo.latestSummary(), "Early stop did not produce a summary.");
    check(stopped.status === "incomplete" && stopped.session_id !== foreign.session.id,
          "The early session status or identifier is wrong.");
    check(stopped.modalities.eeg.availability === "unavailable" && stopped.modalities.eeg.reason === "simulator_busy"
            && stopped.timing.status === "unavailable", "An unrelated EEG stream was attached.");
    check(stopped.modalities.webcam.availability === "unavailable"
            && stopped.modalities.webcam.reason === "no_webcam_measurements", "An empty webcam batch became available.");
    check((await eeg("state")).session.status === "running", "The coordinator stopped a different session.");
  } finally {
    await eeg("stop", { session_id: foreign.session.id });
  }
  results.textContent += `PASS occupied simulator · game-only summary · ${foreign.source.kind} acquisition preserved\n`;

  const probe = { sendMs: 1000, receiveMs: 1004, serverS: 7.002, clockId: "local" };
  const syntheticProbeState = { timing: { clock_id: "local", clock_domain: "simulator_monotonic_seconds",
    acquisition_started_s: 7 }, source: { rate_hz: 128 }, session: { scheduled_samples: 128 } };
  const mapping = mapAnchors([{ browserMs: 900 }, { browserMs: 1500 }], syntheticProbeState, [probe]);
  check(Math.abs(mapping.game_anchors[1].estimated_acquisition_s - .5) < 1e-9
          && mapping.game_anchors[0].schedule_relation === "before_acquisition",
        "Clock midpoint mapping failed its known case.");
  check(mapAnchors([], syntheticProbeState, [{ ...probe, clockId: "different" }]).status === "unavailable",
        "A different simulator clock epoch was accepted.");
  let rejected = false;
  try {
    webcamSummary({ schema: "qraftnet-webcam-summary-v1", session_id: "different", metrics: [] }, summary.session_id);
  } catch { rejected = true; }
  check(rejected, "Webcam record with a different session ID was accepted.");
  results.textContent += "PASS clock arithmetic, epoch isolation and optional webcam session gate\n";
}

try {
  await verify();
  results.dataset.status = "passed";
} catch (error) {
  results.textContent += `FAIL ${error.stack}\n`;
  results.dataset.status = "failed";
}
