import { renderParentReport } from "/parent-report.js";

const get = id => document.getElementById(id);
const save = get("save");
const eegSource = get("eeg-source");
const eegPanel = get("eeg-panel");
const monitor = get("monitor");
const recording = get("recording");
const REPORTS = "/api/demo/v1/reports";
let pending, selected, saving = false, archiveId = null, archiveBusy = false;

function renderSaveState() {
  save.disabled = saving || !pending;
}

async function eegRequest(path, body) {
  const response = await fetch("/api/eeg/v1/" + path, {
    signal: AbortSignal.timeout(10_000),
    ...(body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function updateSource() {
  const archive = eegSource.value === "archive";
  eegSource.disabled = archiveBusy || Boolean(archiveId);
  get("archive-controls").hidden = !archive;
  get("replay-start").disabled = archiveBusy || !recording.value || Boolean(archiveId);
  get("replay-stop").disabled = archiveBusy || !archiveId;
  recording.disabled = archiveBusy || Boolean(archiveId);
  const options = new URLSearchParams({ eeg: eegSource.value });
  const replay = sessionStorage.getItem("qraftnet-unclaimed-replay");
  if (archive && replay) options.set("replay", replay);
  get("launch-assessment").href = "/assessment/?" + options;
}

eegSource.addEventListener("change", () => {
  if (eegSource.value !== "archive") sessionStorage.removeItem("qraftnet-unclaimed-replay");
  get("source-status").textContent = {
    synthetic: archiveId ? "Stop the historical replay before starting a synthetic session." : "Synthetic acquisition follows the game session.",
    archive: "Choose and start a historical recording. It stays separate from the current game.",
    none: "The game will run without EEG.",
  }[eegSource.value];
  if (eegSource.value === "archive") eegPanel.open = true;
  updateSource();
});
eegPanel.addEventListener("toggle", () => {
  if (eegPanel.open && !monitor.hasAttribute("src")) monitor.src = "/monitor/";
});
monitor.addEventListener("load", () => {
  const controls = monitor.contentDocument?.getElementById("controls");
  if (controls) controls.hidden = true;
});
eegRequest("replay-catalog").then(({ recordings }) => {
  recording.replaceChildren(...recordings.map(entry => new Option(`${entry.label} · ${entry.rate_hz} Hz`, entry.id)));
  eegSource.querySelector('[value="archive"]').disabled = !recordings.length;
  updateSource();
}).catch(() => {});
eegRequest("state").then(state => {
  if (!archiveId && state.connection === "streaming" && state.source.kind === "balladeer_lossless_replay") {
    archiveId = state.session.id;
    eegSource.value = "archive";
    eegPanel.open = true;
    updateSource();
  }
}).catch(() => {});

get("replay-start").addEventListener("click", async () => {
  archiveBusy = true;
  updateSource();
  try {
    const state = await eegRequest("state");
    if (state.connection === "disconnected") await eegRequest("connect", {});
    const playback = await eegRequest("replay", { recording_id: recording.value });
    archiveId = playback.session.id;
    sessionStorage.setItem("qraftnet-unclaimed-replay", archiveId);
    get("source-status").textContent = "Historical playback started.";
  } catch (error) {
    get("source-status").textContent = `Replay unavailable. ${error.message}`;
  } finally {
    archiveBusy = false;
    updateSource();
  }
});

get("replay-stop").addEventListener("click", async () => {
  archiveBusy = true;
  updateSource();
  try {
    const state = await eegRequest("state");
    if (state.session.id === archiveId && state.connection === "streaming") {
      await eegRequest("stop", { session_id: archiveId });
    }
    get("source-status").textContent = "Historical playback stopped or completed.";
  } catch (error) {
    get("source-status").textContent = `Could not stop replay. ${error.message}`;
    return;
  } finally {
    archiveBusy = false;
    updateSource();
  }
  archiveId = null;
  updateSource();
});

function refreshDraft() {
  pending = JSON.parse(sessionStorage.getItem("qraftnet-pending-report") ?? "null");
  renderSaveState();
  if (pending) get("session-status").textContent = "Session summary ready. Save a local report to review or print it.";
  const interruption = sessionStorage.getItem("qraftnet-last-interruption");
  get("last-interruption").hidden = !interruption;
  if (interruption) get("interruption-data").textContent = JSON.stringify(JSON.parse(interruption), null, 2);
}
window.addEventListener("pageshow", refreshDraft);
function showViewport() {
  get("browser-viewport").textContent = `Browser viewport ${innerWidth} × ${innerHeight} CSS px`;
}
window.addEventListener("resize", showViewport);
showViewport();
get("launch-assessment").addEventListener("click", event => {
  if (archiveBusy) {
    event.preventDefault();
    return;
  }
  sessionStorage.removeItem("qraftnet-unclaimed-replay");
});

async function request(path = "", options) {
  const response = await fetch(REPORTS + path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error);
  return body;
}

const percent = value => value == null ? null : `${(value * 100).toFixed(1)}%`;
const fixed = value => value == null ? null : value.toFixed(1);
const angle = value => value == null ? null : `${fixed(value)}°`;
const availability = value => value === "available" ? "Available" : "Unavailable";
const labels = {
  simulator_disabled_for_demo: "Disabled for this demo", simulator_busy: "Simulator occupied",
  simulator_start_unavailable: "Simulator could not start", simulator_finalization_unavailable: "Final simulator snapshot unavailable",
  no_simulated_samples: "No simulated samples", no_matching_simulator_session: "No matching simulator session",
  start_anchor_not_observed: "Game start not observed", webcam_adapter_unavailable: "Camera observations unavailable",
  no_webcam_measurements: "No sampled webcam measurements",
  no_scored_samples: "No camera frames sampled during this round",
  neutral_reference_unset: "Neutral calibration was unavailable",
  no_usable_pose: "No usable head pose passed quality checks",
  orientation_unavailable: "The available frames did not yield signed angles",
  estimated_software_clock_mapping: "Software estimate", inconsistent_clock_probes: "Inconsistent clock probes",
  unavailable: "Unavailable",
};

const seconds = value => value == null ? null : `${fixed(value)} s`;
const axisNames = { yaw: "Yaw (left/right)", pitch: "Pitch (up/down)", roll: "Roll (side tilt)" };
const neutralNote = "Near means within 20° of the neutral reference. Time estimates use adjacent usable samples. Unobserved time is excluded.";
const motionNote = "Movement frequency counts adjacent changes of at least 5° per observed minute. These measurements describe head orientation and movement only.";

function card(title, entries) {
  const section = document.createElement("section");
  const heading = document.createElement("h4");
  heading.textContent = title;
  const list = document.createElement("dl");
  for (const [label, value] of entries) {
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = value ?? "—";
    list.append(term, detail);
  }
  section.append(heading, list);
  return section;
}

function renderScoredWebcam(scored) {
  const container = get("webcam-scored");
  container.replaceChildren();
  container.hidden = !scored;
  if (!scored) return;
  const values = scored.session;
  const calibrated = scored.calibration === "ready";
  const axisText = axis => {
    const stats = values.orientation?.[axis];
    return stats ? `${angle(stats.mean)} (${angle(stats.min)} to ${angle(stats.max)}); latest valid ${angle(stats.latest)}` : null;
  };
  container.append(card("Webcam during scored rounds", [
    ["Neutral calibration", calibrated ? "Ready" : "Unavailable"],
    ["Sampled / tracked frames", `${values.sampled_frames} / ${values.tracked_frames}`],
    ["Tracking coverage", percent(values.tracking_coverage)],
    ["Frames failing image checks", values.sampled_frames ? values.failed_image_frames : null],
    ["Signed head orientation", labels[values.orientation_unavailable_reason] ?? "Available"],
    ...Object.keys(axisNames).map(axis => [axisNames[axis], axisText(axis)]),
    ["Estimated time near neutral", seconds(values.near_neutral_s)],
    ["Estimated time away from neutral", seconds(values.away_from_neutral_s)],
    ["Movements per observed minute", fixed(values.movements_per_minute)],
    ["Observed time for movement", seconds(values.movement_observed_s)],
  ]));
  const explanation = document.createElement("p");
  explanation.textContent = `${neutralNote} ${motionNote} Orientation timing and movement frequency are unavailable without consecutive usable samples.`;
  container.append(explanation);
  for (const round of scored.rounds) {
    const [planet, index] = round.round_id.split("-");
    const label = `${planet.charAt(0).toUpperCase()}${planet.slice(1)} · Round ${index}`
      + (round.game_status === "interrupted" ? " (interrupted)" : "");
    container.append(card(label, [
      ["Tracking coverage", round.sampled_frames ? `${percent(round.tracking_coverage)} (${round.tracked_frames}/${round.sampled_frames})` : null],
      ["Image checks failed", round.sampled_frames ? round.failed_image_frames : null],
      ...Object.keys(axisNames).map(axis => [`Mean ${axisNames[axis]}`, angle(round.orientation?.[axis].mean)]),
      ["Near neutral / away", round.near_neutral_s == null ? null : `${seconds(round.near_neutral_s)} / ${seconds(round.away_from_neutral_s)}`],
      ["Movements per observed minute", fixed(round.movements_per_minute)],
      ["Orientation availability", labels[round.orientation_unavailable_reason] ?? "Available"],
    ]));
  }
}

function renderReport(report) {
  const { gameplay: game, eeg, webcam, timing } = report;
  const source = report.selected_eeg_source ?? "synthetic";
  const historical = report.historical_eeg;
  const signal = source === "archive" ? historical : source === "synthetic" ? eeg : null;
  const features = signal?.feature_summary;
  const imageChecks = ["low_resolution", "dark_frame", "bright_frame", "low_contrast"]
    .map(reason => webcam.metrics[reason + "_frames"]);
  const failedImageChecks = imageChecks.every(Number.isFinite)
    ? imageChecks.reduce((sum, count) => sum + count, 0) : null;
  const faces = webcam.metrics.face_count_last_checked_frame;
  selected = report.session_id;
  renderParentReport(get("parent-report"), report);
  get("technical-report").open = false;
  get("report-id").textContent = `${report.session_id} · ${report.schema} · ${new Date(report.saved_at).toLocaleString()}`;
  get("measurements").replaceChildren(
    card("Gameplay", [
      ["Session", report.status === "completed" ? "Complete" : "Incomplete"],
      ["Rules", game.protocol === "astro-rescue-0.2" ? "Fixed" : "Varied"],
      ["Scored rounds", `${game.completed_rounds} / ${game.planned_rounds}`],
      ["Scored seconds", game.scored_seconds],
      ["Correct selections", game.metrics?.hits], ["Omissions", game.metrics?.omissions],
      ["Commissions", game.metrics?.commissions], ["Interaction rate (items/min)", fixed(game.metrics?.interaction_rate)],
    ]),
    card(source === "archive" ? "Historical BALLADEER EEG · separate session"
      : source === "synthetic" ? "Synthetic EEG" : "No EEG selected", [
      ["Signal", availability(signal?.availability)],
      ["Acquisition note", source === "archive" ? (historical ? historical.playback_status : "No matching replay snapshot")
        : source === "none" ? "Disabled for this game" : labels[eeg.reason]],
      ...(source === "archive" ? [["Archived recording", historical?.recording_label], ["Replay ID", historical?.playback_id]] : []),
      ["Samples delivered", signal?.delivered_samples], ["Valid windows", signal?.quality?.valid_windows],
      ["Rejected windows", signal?.quality?.rejected_windows], ["Usable fraction", percent(signal?.quality?.usable_fraction)],
      ["Quality scope", signal?.quality ? (signal.quality.provisional ? "Preview" : "Final") : null],
      ["Extracted features", availability(signal?.feature_available ? "available" : "unavailable")],
      ["Configured features per channel", features?.configured_features_per_channel],
      ["Latest window mean spectral entropy (0–1)", features?.mean_latest_window_spectral_entropy?.toFixed(3)],
      ["Mean relative theta power", percent(features?.mean_latest_window_theta_relative_power)],
      ["Mean relative alpha power", percent(features?.mean_latest_window_alpha_relative_power)],
      ["Mean relative beta power", percent(features?.mean_latest_window_beta_relative_power)],
    ]),
    card(webcam.scored ? "Webcam playthrough diagnostics" : "Webcam observations", [
      ["Measurements", availability(webcam.availability)], ["Note", labels[webcam.reason]],
      ["Sampled frames", webcam.metrics.sampled_frames],
      ["Tracking coverage", percent(webcam.metrics.usable_pose_fraction)],
      ["Frames failing image checks", webcam.metrics.sampled_frames ? failedImageChecks : null],
      ["Faces in latest sampled frame", faces == null ? null : faces === 2 ? "Multiple" : faces],
      ...(!webcam.scored ? [
        ["Latest yaw / left-right", angle(webcam.metrics.latest_head_yaw)],
        ["Latest pitch / up-down", angle(webcam.metrics.latest_head_pitch)],
        ["Latest roll / side tilt", angle(webcam.metrics.latest_head_roll)],
        ["Near neutral reference", percent(webcam.metrics.near_reference_fraction)],
      ] : [["Scope", "All sampled playthrough phases after practice"]]),
      ["Mean adjacent head step (°)", fixed(webcam.metrics.mean_adjacent_head_step)],
    ]),
    card("Timing", [
      ["Clock mapping", labels[timing.status]], ["Game anchors", timing.anchor_count],
      ["Probe round trip (ms)", fixed(timing.round_trip_ms)],
    ]),
  );
  renderScoredWebcam(webcam.scored);
  get("limitations").replaceChildren(...report.limitations.map(text => {
    const item = document.createElement("li");
    item.textContent = text;
    return item;
  }));
  get("report").hidden = false;
  for (const button of get("history").querySelectorAll("button")) {
    if (button.dataset.sessionId === selected) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
}

async function openReport(id) {
  try {
    renderReport(await request(`/${id}`));
  } catch {
    get("history-status").textContent = "Could not load that local report.";
  }
}

async function refreshHistory() {
  try {
    const { reports } = await request();
    get("history-status").textContent = reports.length ? "" : "No saved reports.";
    get("history").replaceChildren(...reports.map(row => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.dataset.sessionId = row.session_id;
      const stamp = new Date(row.saved_at).toLocaleString();
      button.textContent = `${row.status === "completed" ? "Complete" : "Incomplete"} · ${stamp} · ${row.session_id.slice(0, 8)}`;
      if (row.session_id === selected) button.setAttribute("aria-current", "true");
      button.addEventListener("click", () => openReport(row.session_id));
      item.append(button);
      return item;
    }));
  } catch {
    get("history-status").textContent = "Local reports unavailable.";
  }
}

save.addEventListener("click", async () => {
  const summary = pending;
  if (!summary || saving) return;
  saving = true;
  renderSaveState();
  try {
    renderReport(await request("", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(summary),
    }));
    if (pending === summary) {
      pending = null;
      sessionStorage.removeItem("qraftnet-pending-report");
      get("session-status").textContent = "Report saved locally.";
    }
    await refreshHistory();
  } catch (error) {
    if (pending === summary) get("session-status").textContent = error.message === "session_report_conflict"
      ? "A different report is already saved for this session." : "Could not save the demo report.";
  } finally {
    saving = false;
    renderSaveState();
  }
});
get("print").addEventListener("click", () => window.print());
get("print-technical").addEventListener("click", () => {
  document.body.classList.add("print-technical");
  window.print();
});
window.addEventListener("afterprint", () => document.body.classList.remove("print-technical"));
refreshHistory();
