import { extractBehaviorFeatures } from "./behavior-features.js";

const input = document.getElementById("demo-log");
const save = document.getElementById("save-features");
const status = document.getElementById("extractor-status");
const output = document.getElementById("feature-output");
const preview = document.getElementById("feature-preview");
let generation = 0;
let serialized = "";

input.addEventListener("change", async () => {
  const request = ++generation;
  const file = input.files[0];
  serialized = "";
  save.disabled = true;
  output.hidden = true;
  preview.textContent = "";
  status.textContent = file ? "Replaying gameplay events…" : "";
  if (!file) return;
  try {
    const raw = await file.text();
    if (request !== generation) return;
    const result = extractBehaviorFeatures(JSON.parse(raw));
    serialized = JSON.stringify(result, null, 2);
    preview.textContent = serialized;
    output.hidden = false;
    save.disabled = false;
    status.textContent = `${result.session.completed_rounds} of ${result.session.planned_rounds} rounds completed.`;
  } catch (error) {
    if (request !== generation) return;
    status.textContent = error instanceof SyntaxError ? "The selected file is not valid JSON." : error.message;
  }
});

save.addEventListener("click", () => {
  if (!serialized) return;
  const url = URL.createObjectURL(new Blob([serialized], { type: "application/json" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: "astro-rescue-features.json" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
