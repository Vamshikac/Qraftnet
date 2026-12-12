import { createNarration } from "./narration.js";

const SCENE_MS = { launch: 1800, hyperspace: 1900, arrival: 2200, rescue: 2200, celebration: 2800 };
const CHORDS = [[48, 55, 62], [45, 52, 60], [41, 48, 55], [43, 50, 57]];

function soundtrack(win) {
  let context, master, interval;
  let chord = 0;
  const running = new Map();
  const supported = typeof win.AudioContext === "function";
  function note(midi, at, length, level, type) {
    const tone = context.createOscillator();
    const envelope = context.createGain();
    tone.type = type;
    tone.frequency.value = 440 * 2 ** ((midi - 69) / 12);
    envelope.gain.setValueAtTime(0, at);
    envelope.gain.linearRampToValueAtTime(level, at + Math.min(.45, length / 3));
    envelope.gain.linearRampToValueAtTime(0, at + length);
    tone.connect(envelope).connect(master);
    tone.onended = () => { running.delete(tone); tone.disconnect(); envelope.disconnect(); };
    running.set(tone, envelope);
    tone.start(at);
    tone.stop(at + length);
  }
  function ambient() {
    const at = context.currentTime;
    CHORDS[chord++ % CHORDS.length].forEach((pitch, index) =>
      note(pitch, at + index * .23, 2.7, .075, "sine"));
  }
  return {
    supported,
    start(cue, onError) {
      if (!supported || interval !== undefined) return;
      try {
        if (!context) {
          context = new win.AudioContext();
          master = context.createGain();
          master.connect(context.destination);
        }
        master.gain.value = .42;
        context.resume().catch(onError);
        ambient();
        interval = win.setInterval(ambient, 3100);
        if (cue) [72, 76, 79].forEach((pitch, index) =>
          note(pitch, context.currentTime + .09 * index, .32, .13, "triangle"));
      } catch {
        onError();
      }
    },
    stop() {
      win.clearInterval(interval);
      interval = undefined;
      if (master) master.gain.value = 0;
      running.forEach((envelope, tone) => { tone.onended = null; tone.disconnect(); envelope.disconnect(); tone.stop(); });
      running.clear();
    },
  };
}

export function createImmersion(doc, win, record) {
  const get = id => doc.getElementById(id);
  const scene = get("scene");
  const home = get("nova-home");
  const mission = get("nova-mission");
  home.append(get("nova-template").content.cloneNode(true));
  const panel = get("nova");
  const dialogue = get("nova-dialogue");
  const status = get("nova-status");
  const voice = get("nova-voice");
  const replay = get("nova-replay");
  const sound = get("nova-sound");
  const mute = get("nova-mute");
  const motion = get("nova-motion");
  const skip = get("nova-skip");
  const settings = get("nova-settings");
  const toggle = get("nova-toggle");
  const audio = soundtrack(win);
  const motionPreference = win.matchMedia("(prefers-reduced-motion: reduce)");
  let voiceOn = false, soundOn = false, muted = false, reduced = motionPreference.matches;
  let active = false, transition, timer;

  function showStatus(text) {
    status.textContent = text;
    status.hidden = !text;
  }
  const narration = createNarration(win, {
    onSpeaking: speaking => panel.toggleAttribute("data-speaking", speaking),
    onStatus: showStatus,
  });
  const speechAvailable = narration.available;
  function speak() {
    if (!active || muted || !speechAvailable || doc.hidden) return;
    narration.announce(dialogue.textContent);
  }
  function finish(reason) {
    if (!transition) return;
    win.clearTimeout(timer);
    record("transition_end", { ...transition, reason });
    transition = null;
    delete scene.dataset.playing;
    delete doc.documentElement.dataset.flight;
    if (doc.activeElement === skip && reason !== "navigation") toggle.focus();
    skip.hidden = true;
    if (reason === "skipped" || reason === "hidden") scene.hidden = true;
  }
  function sync() {
    for (const [button, enabled] of [[voice, voiceOn], [sound, soundOn], [mute, muted], [motion, reduced]]) {
      button.setAttribute("aria-pressed", String(enabled));
    }
    doc.documentElement.toggleAttribute("data-reduced-motion", reduced);
    motion.disabled = motionPreference.matches;
    replay.disabled = muted || !speechAvailable;
  }
  function syncAudio(cue = false) {
    if (active && soundOn && !muted && !doc.hidden) {
      audio.start(cue, () => { if (active) showStatus("Audio is unavailable on this device."); });
    } else audio.stop();
  }
  voice.disabled = !speechAvailable;
  sound.disabled = !audio.supported;
  voice.onclick = () => {
    voiceOn = !voiceOn;
    sync();
    if (voiceOn) speak();
    else narration.stop();
  };
  replay.onclick = speak;
  sound.onclick = () => { soundOn = !soundOn; sync(); syncAudio(); };
  mute.onclick = () => {
    muted = !muted;
    sync();
    if (muted) narration.stop();
    else if (voiceOn) speak();
    syncAudio();
  };
  let reduceInGame = false;
  function changeMotion() {
    reduced = motionPreference.matches || reduceInGame;
    sync();
    if (reduced) finish("reduced_motion");
  }
  motion.onclick = () => { reduceInGame = !reduceInGame; changeMotion(); };
  motionPreference.addEventListener("change", changeMotion);
  skip.onclick = () => finish("skipped");
  function showSettings(open) {
    settings.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
  }
  toggle.onclick = () => showSettings(settings.hidden);
  panel.addEventListener("keydown", event => {
    if (event.key !== "Escape" || settings.hidden) return;
    event.preventDefault();
    showSettings(false);
    toggle.focus();
  });
  doc.addEventListener("visibilitychange", () => {
    if (doc.hidden) {
      narration.stop();
      audio.stop();
      finish("hidden");
    }
  });
  sync();
  return {
    show({ text, mood = "friendly", effect, progress, location = "mission", blockId = null, roundId = null }) {
      finish("navigation");
      narration.stop();
      audio.stop();
      active = location !== "scored";
      doc.documentElement.toggleAttribute("data-scored", !active);
      panel.hidden = !active;
      showSettings(false);
      scene.hidden = true;
      if (!active) return;
      (location === "home" ? home : mission).append(panel);
      dialogue.textContent = text;
      panel.dataset.mood = mood;
      showStatus(speechAvailable ? "" : "Voice is unavailable. Read NOVA’s subtitles here.");
      if (effect) {
        transition = { scene: effect, blockId, roundId };
        record("transition_start", transition);
        if (location === "mission") {
          scene.dataset.scene = effect;
          scene.dataset.planet = blockId ?? "lumen";
          scene.style.setProperty("--flight-progress", progress ?? 0);
          scene.hidden = false;
        }
        if (reduced) finish("reduced_motion");
        else {
          scene.dataset.playing = "";
          doc.documentElement.dataset.flight = effect;
          skip.hidden = false;
          timer = win.setTimeout(() => finish("finished"), SCENE_MS[effect]);
        }
      }
      if (voiceOn) speak();
      syncAudio(Boolean(effect));
    },
  };
}
