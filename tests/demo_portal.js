import { makeBoard, makeRuleCheck, practice, protocol } from "/game/protocol.js";

const options = new URLSearchParams(location.search);
const get = id => document.getElementById(id);
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const require = (pass, message) => { if (!pass) throw new Error(message); };
async function wait(check, message, timeout = 12000) {
  const end = Date.now() + timeout;
  do {
    const value = check();
    if (value) return value;
    await sleep(40);
  } while (Date.now() < end);
  throw new Error(message);
}

function follow(link, step) {
  const url = new URL(link.href);
  for (const name of ["camera", "camera-native", "archive", "no-eeg", "real-clock", "interrupt", "operator-stop", "variation"]) {
    if (options.has(name)) url.searchParams.set(name, "");
  }
  url.searchParams.set("portal-test", step);
  link.href = url.href;
  link.click();
}

const source = options.has("archive") ? "archive" : options.has("no-eeg") ? "none" : "synthetic";
const real = options.has("real-clock") || options.has("camera") || options.has("camera-native");
const interrupted = options.has("interrupt");
const operatorStop = options.has("operator-stop");
const variation = options.has("variation");

async function setupCamera() {
  if (!options.has("camera") && !options.has("camera-native")) return null;
  require(!get("assessment-camera").hasAttribute("src"), "Camera loaded before opt-in");
  get("camera-panel").open = true;
  const win = await wait(() => {
    const camera = get("assessment-camera").contentWindow;
    return camera?.qraftnetWebcam && camera;
  }, "Camera adapter failed to load");
  let timer;
  let move = () => {};
  if (options.has("camera-native")) {
    await new Promise(resolve => {
      const button = document.createElement("button");
      button.id = "run-native-camera";
      button.textContent = "Enable the camera for this local test";
      document.body.prepend(button);
      button.onclick = () => {
        win.document.getElementById("start").click();
        button.remove();
        resolve();
      };
    });
  } else {
    const face = new Image();
    face.src = "/tests/webcam-vendor-portrait.jpg";
    await face.decode();
    const canvas = win.document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 480;
    const ctx = canvas.getContext("2d");
    let sequence = 0;
    let moving = false;
    move = () => { moving = true; };
    const draw = () => {
      ctx.fillStyle = "#595959";
      ctx.fillRect(0, 0, 640, 480);
      const width = face.naturalWidth * .8;
      const tilt = moving ? [0, .43, 0, -.43][Math.floor(sequence / 16) % 4] : 0;
      ctx.save();
      ctx.translate(320, 160);
      ctx.rotate(tilt);
      ctx.drawImage(face, (face.naturalWidth - width) / 2, 0, width, width * .75, -320, -160, 640, 480);
      ctx.restore();
      ctx.fillStyle = sequence++ % 2 ? "#fff" : "#111";
      ctx.fillRect(0, 0, 12, 12);
    };
    draw();
    const stream = canvas.captureStream(10);
    timer = setInterval(draw, 100);
    win.navigator.mediaDevices.getUserMedia = async ({audio}) => {
      require(!audio, "Unexpected audio request");
      return stream;
    };
    win.document.getElementById("start").click();
  }
  try {
    await wait(() => win.qraftnetWebcam.activeSessionId(), "Camera did not start", 18000);
    require(get("launch").disabled, "Uncalibrated webcam did not gate launch");
    win.document.getElementById("reference").click();
    await wait(() => get("assessment-camera-status").textContent.includes("Neutral position saved"),
      "Neutral calibration did not complete", 12000);
    move();
    return { win, stream: win.document.getElementById("video").srcObject, timer };
  } catch (error) {
    clearInterval(timer);
    throw error;
  }
}

async function assessment() {
  require(window === window.top, "Assessment was framed");
  await wait(() => window.qraftnetDemo && get("launch").onclick, "Game did not load");
  const fixture = await setupCamera();
  try {
    const nativeTime = performance.now.bind(performance);
    let offset = 0;
    if (!real) performance.now = () => nativeTime() + offset;
    get("launch").click();
    get("board").children[0].click();
    get("next").click();
    makeBoard(practice).forEach((item, index) => { if (item.target) get("board").children[index].click(); });
    get("next").click();
    get("next").click();
    const id = await wait(() => window.qraftnetDemo.activeSessionId(), "Game session ID unavailable");
    if (source === "synthetic") {
      await wait(() => get("status").textContent.includes("acquisition started"), "EEG failed to start");
    }
    if (fixture) {
      await wait(() => fixture.win.qraftnetWebcam.activeSessionId() === id, "Camera ID mismatch");
      require(fixture.win.qraftnetWebcam.readiness().referenceStatus === "ready", "Game binding discarded neutral calibration");
    }
    if (!real && !interrupted && !operatorStop) await sleep(8000);
    if (operatorStop) {
      window.confirm = () => false;
      get("stop").click();
      require(window.qraftnetDemo.activeSessionId() === id, "Cancel ended the mission");
      window.confirm = () => true;
      get("stop").click();
    }
    missions: for (const [index, planet] of (operatorStop ? [] : protocol.blocks).entries()) {
      get("route").children[index].click();
      get("next").click();
      get("board").children[makeRuleCheck(planet.ruleId, planet.rounds[0].seed).findIndex(item => item.target)].click();
      get("next").scrollIntoView({ block: "start" });
      get("next").click();
      for (const round of planet.rounds) {
        await wait(() => {
          if (get("stage").textContent === "Rescue ended early") throw new Error(get("detail").textContent);
          return get("board").children.length === 24 && !get("board").children[0].disabled;
        }, "Scored grid did not open");
        if (interrupted) {
          window.dispatchEvent(new Event("resize"));
          break missions;
        }
        const board = makeBoard(round);
        const targets = board.flatMap((item, index) => item.target ? [index] : []);
        for (const cell of targets.slice(0, variation && index === 3 ? 3 : 1)) get("board").children[cell].click();
        if (variation && index === 0) get("board").children[board.findIndex(item => !item.target)].click();
        offset += round.durationMs + 30;
        await wait(() => ["Round complete", "Mission complete", "Rescue complete"].includes(get("stage").textContent),
                   "Round did not finish", 25000);
        if (get("stage").textContent !== "Rescue complete") get("next").click();
      }
    }
    await wait(() => !get("review-report").hidden, "Report handoff not ready", 20000);
    if (fixture) require(fixture.stream.getTracks().every(track => track.readyState === "ended"), "Camera was not released");
    if (interrupted || operatorStop) {
      const d = JSON.parse(sessionStorage.getItem("qraftnet-last-interruption"));
      const reason = operatorStop ? "operator_stop" : "layout_change";
      const trigger = operatorStop ? "stop_button" : "window_resize";
      require(d.reason === reason && d.trigger === trigger && d.round === (operatorStop ? null : 1) &&
        d.phase === (operatorStop ? "between_rounds" : "scored_grid") && !d.viewport.embedded &&
        d.viewport.width === innerWidth && get("detail").textContent.includes(trigger), "Missing exact interruption diagnosis");
    }
    sessionStorage.setItem("qraftnet-portal-test-id", id);
    follow(get("review-report"), "report");
  } finally {
    if (fixture) {
      clearInterval(fixture.timer);
      for (const track of fixture.stream.getTracks()) track.stop();
    }
  }
}

async function report() {
  const id = sessionStorage.getItem("qraftnet-portal-test-id");
  await wait(() => !get("save").disabled, "Draft lost during navigation");
  const url = "/api/demo/v1/reports/" + id;
  require(!(await fetch(url)).ok, "Report saved before the explicit confirmation");
  get("save").click();
  await wait(() => !get("report").hidden, "Saved report did not render");
  const saved = await fetch(url).then(response => response.json());
  const family = get("parent-report");
  require(family?.textContent.includes("EEG used in this session") &&
    family.textContent.includes("cannot diagnose ADHD"), "Missing family report scope");
  const expectedEEG = source === "archive" ? "separate historical session" :
    source === "none" ? "No EEG was selected" : "Simulated EEG was selected";
  require(family.textContent.includes(expectedEEG), "Family report EEG source wording does not match the saved source");
  require(saved.selected_eeg_source === source && !saved.prediction_available, "Source or prediction mismatch");
  if (interrupted || operatorStop) {
    require(saved.status === "incomplete" && saved.gameplay.completed_rounds === 0 &&
      get("interruption-data").textContent.includes(operatorStop ? "operator_stop" : "window_resize"),
    "Interrupted draft or diagnosis was lost");
    require(family.textContent.includes("0 of 12 scored rounds") &&
      family.textContent.includes("At least six completed rounds") && !family.textContent.includes("out of 18"),
    "The family report inferred a trend from unscored rounds");
  } else {
    require(saved.status === "completed" && saved.gameplay.scored_seconds === 240 && saved.gameplay.metrics.hits === (variation ? 18 : 12),
            "Recorded game scores differ");
    require(family.querySelectorAll("tbody tr").length === 12 && saved.gameplay.round_results.length === 12,
            "Game round results did not reach the family report");
    if (variation) require(family.textContent.includes("rose (3 to 9 out of 18)") && family.textContent.includes("fell (3 to 0)"),
      "Gameplay comparisons do not match the two groups of rounds");
    const signal = source === "archive" ? saved.historical_eeg : saved.eeg;
    if (source !== "none") require(signal?.quality?.valid_windows > 0 &&
      signal.feature_summary.mean_latest_window_alpha_relative_power >= 0, "EEG features unavailable");
    if (source === "archive") require(signal.relationship_to_game === "separate_historical_session" &&
      signal.playback_id !== id && saved.eeg.availability === "unavailable", "Archived signal joined to live game");
    if (source === "none") require(saved.eeg.availability === "unavailable", "Stale EEG data");
    if (real && source === "synthetic") require(saved.timing.status === "estimated_software_clock_mapping" &&
      saved.timing.anchor_count === 38, "Clock mapping unavailable");
    if (options.has("camera") || options.has("camera-native")) {
      const scored = saved.webcam.scored;
      require(scored?.calibration === "ready" && scored.rounds.length === 12 &&
        scored.session.orientation_frames > 0 && scored.session.near_neutral_s != null &&
        scored.session.away_from_neutral_s != null && scored.session.movements_per_minute != null &&
        ["yaw", "pitch", "roll"].every(axis => Number.isFinite(scored.session.orientation[axis].mean)),
      "Calibrated scored camera fields did not reach the report");
      if (options.has("camera")) {
        require(scored.session.away_from_neutral_s > 0 && scored.session.movement_events > 0,
          "Controlled portrait motion did not reach the report");
      }
      require(!get("webcam-scored").hidden && get("webcam-scored").textContent.includes("Nebula"),
        "Scored camera fields were not rendered");
      require(family.textContent.includes("sampled frames during scored rounds") &&
        family.textContent.includes("farther away for"), "Calibrated webcam summary did not reach the family report");
    }
  }
  const results = get("results");
  results.textContent = "PASS full-page playthrough · " + saved.gameplay.completed_rounds + " rounds · " +
    source + " EEG · webcam " + saved.webcam.availability + " · saved report";
  results.dataset.status = "passed";
}

if (location.pathname === "/tests/demo_portal.html") {
  options.set("portal-test", "setup");
  location.replace("/?" + options);
} else {
  const results = document.createElement("pre");
  results.id = "results";
  results.dataset.status = "running";
  document.body.append(results);
  try {
    const step = options.get("portal-test");
    if (step === "assess") {
      await assessment();
    } else if (step === "report") {
      await report();
    } else {
      require(!get("demo"), "Portal still embeds Astro Rescue");
      if (source === "archive") await wait(() => get("recording").options.length, "Archive catalog unavailable", 20000);
      get("eeg-source").value = source;
      get("eeg-source").dispatchEvent(new Event("change"));
      if (source === "archive") {
        get("replay-start").click();
        await wait(() => get("source-status").textContent.includes("playback started"), "Replay did not start", 20000);
      }
      follow(get("launch-assessment"), "assess");
    }
  } catch (error) {
    results.textContent = "FAIL " + error.stack;
    results.dataset.status = "failed";
  }
}
