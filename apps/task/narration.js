// Keep browser speech asynchronous and independent of assessment timing.
const CANCEL_SETTLE_MS = 75;
const QUEUE_LIMIT_MS = 1500;
const START_LIMIT_MS = 4500;

export function createNarration(win, { onSpeaking, onStatus }) {
  const synth = win.speechSynthesis;
  const available = Boolean(synth && win.SpeechSynthesisUtterance);
  let pending, current, timer, preferredVoice, readyAt = 0;
  const now = () => win.performance.now();

  function clear() {
    win.clearTimeout(timer);
    timer = undefined;
  }

  function cancelCurrent() {
    if (!current) return;
    current = null;
    readyAt = now() + CANCEL_SETTLE_MS;
    synth.cancel();
    onSpeaking(false);
  }

  function stop() {
    pending = null;
    clear();
    cancelCurrent();
  }

  function voicesForRequest() {
    const english = synth.getVoices().filter(voice => /^en(?:-|$)/i.test(voice.lang));
    const local = english.filter(voice => voice.localService);
    const rank = voice => Number(voice.voiceURI === preferredVoice && Boolean(preferredVoice)) * 4
      + Number(/natural|neural|enhanced/i.test(voice.name)) * 2 + Number(voice.default);
    local.sort((a, b) => rank(b) - rank(a));
    // Online voices can be listed even when their provider cannot serve audio.
    if (local.length) return [...local.slice(0, 2), null];
    const remote = english.find(voice => /natural|neural|enhanced/i.test(voice.name)) ?? english[0];
    return remote ? [remote, null] : [null];
  }

  function fail(request, error) {
    if (pending !== request) return;
    if (error !== "not-allowed" && request.next < request.voices.length) {
      waitForQueue(request);
      return;
    }
    pending = null;
    onStatus(error === "not-allowed"
      ? "The browser blocked automatic speech. Use Replay voice to hear this message."
      : "Voice did not respond. Replay voice can try again. NOVA’s subtitles are still here.");
  }

  function waitForQueue(request) {
    if (pending !== request) return;
    if (now() < readyAt || synth.speaking || synth.pending) {
      if (now() - request.waitSince >= QUEUE_LIMIT_MS) {
        pending = null;
        onStatus("The browser’s speech queue is busy. Use Replay voice to try again.");
        return;
      }
      timer = win.setTimeout(() => waitForQueue(request), CANCEL_SETTLE_MS);
      return;
    }
    const candidate = request.voices[request.next++];
    const utterance = new win.SpeechSynthesisUtterance(request.text);
    if (candidate) utterance.voice = candidate;
    utterance.lang = candidate?.lang ?? "en";
    utterance.rate = .92;
    current = utterance;
    let progressed = false;
    function complete(error) {
      if (current !== utterance) return;
      current = null;
      clear();
      onSpeaking(false);
      if (error && !progressed) {
        request.waitSince = now();
        readyAt = now() + CANCEL_SETTLE_MS;
        fail(request, error);
      } else {
        pending = null;
        if (!error && candidate?.localService) preferredVoice = candidate.voiceURI;
        if (error) onStatus("Voice stopped early. You can replay this message.");
      }
    }
    function trackProgress() {
      if (current !== utterance) return;
      clear();
      onSpeaking(true);
      timer = win.setTimeout(() => {
        if (current !== utterance) return;
        stop();
        onStatus("Voice took too long to finish. You can replay this message.");
      }, Math.max(15000, request.text.length * 160));
    }
    utterance.onstart = trackProgress;
    utterance.onboundary = () => {
      if (current !== utterance || progressed) return;
      progressed = true;
      trackProgress();
    };
    utterance.onend = () => complete();
    utterance.onerror = event => complete(event?.error ?? "synthesis-failed");
    timer = win.setTimeout(() => {
      if (current !== utterance) return;
      cancelCurrent();
      request.waitSince = now();
      fail(request, "synthesis-failed");
    }, START_LIMIT_MS);
    try {
      synth.speak(utterance);
    } catch {
      complete("synthesis-failed");
    }
  }

  return {
    available,
    announce(text) {
      if (!available || !text) return;
      stop();
      onStatus("");
      // Read the current list on each cue so late voice discovery affects the next cue.
      const request = { text, voices: voicesForRequest(), next: 0, waitSince: now() };
      pending = request;
      waitForQueue(request);
    },
    stop,
  };
}
