const planetNames = { lumen: "Lumen", aqua: "Aqua", ember: "Ember", nebula: "Nebula" };
const missing = "Unavailable";
const percent = value => value == null ? missing : `${(value * 100).toFixed(1)}%`;
const seconds = value => value == null ? missing : `${value.toFixed(1)} s`;

function paragraph(text) {
  const element = document.createElement("p");
  element.textContent = text;
  return element;
}

function section(title, text) {
  const element = document.createElement("section");
  const heading = document.createElement("h4");
  heading.textContent = title;
  element.append(heading, ...text.map(paragraph));
  return element;
}

function describePlay(game) {
  const text = [`The player completed ${game.completed_rounds} of ${game.planned_rounds} scored rounds (${game.scored_seconds} seconds of scored play).`];
  if (game.metrics) {
    const { hits, omissions, commissions } = game.metrics;
    text.push(`They found ${hits} of ${hits + omissions} matching aliens and selected ${commissions} non-matching aliens.`);
  }
  const completed = game.round_results?.filter(round => round.status === "completed");
  if (!completed) {
    text.push("This saved report has session totals only. Round-by-round changes are unavailable.");
  } else if (completed.length < 6) {
    text.push("At least six completed rounds are needed to compare separate groups of three at the start and end.");
  } else {
    const totals = rounds => rounds.reduce((summary, { metrics }) => ({
      hits: summary.hits + metrics.hits, other: summary.other + metrics.commissions,
    }), { hits: 0, other: 0 });
    const first = totals(completed.slice(0, 3));
    const last = totals(completed.slice(-3));
    const direction = (early, late) => late === early ? "stayed the same" : late > early ? "rose" : "fell";
    text.push(`From the first three completed rounds to the last three, matching picks ${direction(first.hits, last.hits)} (${first.hits} to ${last.hits} out of 18). Non-matching picks ${direction(first.other, last.other)} (${first.other} to ${last.other}).`);
    text.push(`The counts describe this playthrough. ${game.protocol === "astro-rescue-0.3" ? "Search rules and layouts varied by round or planet." : "The search rule stayed the same and layouts varied across rounds."} These differences do not establish a change in attention or ability.`);
  }
  return text;
}

function describeCamera(webcam) {
  const scored = webcam.scored?.session;
  if (!scored?.sampled_frames) {
    return [webcam.availability === "available" && !scored
      ? "This saved report has no camera measurements grouped by scored round."
      : "Scored-round camera measurements are unavailable for this session."];
  }
  const text = [`The camera could estimate head position in ${scored.tracked_frames} of ${scored.sampled_frames} sampled frames during scored rounds (${percent(scored.tracking_coverage)}). Practice and breaks are excluded.`];
  if (scored.near_neutral_s != null && scored.away_from_neutral_s != null) {
    text.push(`Of the time the camera could estimate, head position was within 20 degrees of the starting position for ${seconds(scored.near_neutral_s)} and farther away for ${seconds(scored.away_from_neutral_s)}. Time without reliable tracking is excluded.`);
  } else {
    text.push("Time near or farther from the starting position could not be estimated from the available camera samples.");
  }
  if (scored.movement_events != null && scored.movements_per_minute != null) {
    text.push(`The camera recorded ${scored.movement_events} changes in head position of at least 5 degrees between nearby samples (${scored.movements_per_minute.toFixed(1)} per minute of usable observations).`);
  } else {
    text.push("There were too few consecutive usable samples to estimate how often head position changed.");
  }
  return text;
}

function describeEEG(report) {
  if (report.selected_eeg_source === "archive") {
    const capture = report.historical_eeg;
    return ["Historical EEG from the BALLADEER research archive was selected. Any replay comes from a separate historical session. The game did not record live EEG.",
      capture?.availability === "available" ? "An archived recording was available during the demonstration."
        : "The historical recording was unavailable in the saved results."];
  }
  if (report.selected_eeg_source === "none") return ["No EEG was selected for this session."];
  return ["Simulated EEG was selected. This session contains no measurements of your child’s brain activity.",
    report.eeg.availability === "available" ? "The computer generated this signal for demonstration."
      : "The simulator did not supply samples for this report."];
}

function roundTable(game, webcam) {
  const scores = game.round_results ?? [];
  const camera = new Map((webcam.scored?.rounds ?? []).map(round => [round.round_id, round]));
  const ids = scores.length ? scores.map(round => round.round_id) : [...camera.keys()];
  if (!ids.length) return null;
  const scoresById = new Map(scores.map(round => [round.round_id, round]));
  const table = document.createElement("table");
  table.createCaption().textContent = "What was recorded in each round";
  const header = table.createTHead().insertRow();
  for (const label of ["Round", "Matching picks", "Other picks", "Camera coverage", "Near / farther from start", "Moves per min."]) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = label;
    header.append(cell);
  }
  const body = table.createTBody();
  for (const id of ids) {
    const score = scoresById.get(id);
    const observation = camera.get(id);
    const [planet, index] = id.split("-");
    const row = body.insertRow();
    const heading = document.createElement("th");
    heading.scope = "row";
    heading.textContent = `${planetNames[planet]} ${index}`;
    row.append(heading);
    const status = { not_started: "Not played", interrupted: "Interrupted", incomplete: "Incomplete" };
    row.insertCell().textContent = score?.metrics ? `${score.metrics.hits} / 6` : status[score?.status] ?? missing;
    row.insertCell().textContent = score?.metrics?.commissions ?? "—";
    row.insertCell().textContent = percent(observation?.tracking_coverage);
    row.insertCell().textContent = observation?.near_neutral_s == null ? missing
      : `${seconds(observation.near_neutral_s)} / ${seconds(observation.away_from_neutral_s)}`;
    row.insertCell().textContent = observation?.movements_per_minute?.toFixed(1) ?? missing;
  }
  return table;
}

export function renderParentReport(container, report) {
  container.replaceChildren(
    section("How the game went", describePlay(report.gameplay)),
    section("What the camera observed", describeCamera(report.webcam)),
    section("EEG used in this session", describeEEG(report)),
    section("What these results can tell you", [
      "This report describes one game session. Camera measurements describe head position and movement. They cannot tell where your child looked or how attentive they were. The game and this report cannot diagnose ADHD.",
    ]),
    section("What you can do next", [
      "Ask your child what felt easy or hard. In everyday activities, notice what helps them get started or stay comfortable, such as a quieter space, one instruction at a time, or a short break.",
      "If you have ongoing concerns about everyday activities at home or at school, you can share your observations with your child’s teacher or health care professional.",
    ]),
  );
  const table = roundTable(report.gameplay, report.webcam);
  if (table) {
    const wrapper = document.createElement("div");
    wrapper.className = "family-table";
    wrapper.append(table);
    container.append(wrapper);
  }
}
