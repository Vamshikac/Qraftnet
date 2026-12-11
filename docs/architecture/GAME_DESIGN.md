# Astro Rescue game design

## Play the local prototype

From the repository root, run the following in the existing Python 3.12 virtual environment. Open [Astro Rescue on localhost](http://127.0.0.1:8000/) in a desktop browser.

```powershell
& .\.venv\Scripts\python.exe -B -m http.server 8000 --bind 127.0.0.1 --directory apps/task
```

Use the interactive tutorial, complete the untimed practice, and follow the route through Planet Lumen, Planet Aqua, Planet Ember, and Planet Nebula. Only the next planet is available. Each briefing shows the active rule. A four-choice unscored check must be passed before the first mission and whenever the rule changes. Between rounds you can continue or take a recorded break. At the end, download the synthetic demonstration log or return to orbit. The game uses local assets and records no personal fields. All scoring and event capture run in the browser. Logs live in memory until restart or page closure. Use only synthetic sessions and keep downloaded logs out of Git.

## Design and framework

Astro Rescue is an original selective visual search task for a planned age range of 6–12. A child plays an explorer rescuing stranded creatures. The initial tutorial and untimed practice use the Lumen rule.

| Planet | Rule for all three rounds |
| --- | --- |
| Lumen | Two antennae and a striped belly |
| Aqua | One antenna and a plain belly |
| Ember | Two antennae and a plain belly |
| Nebula | One antenna and a striped belly |

Use browser-native HTML, CSS, and JavaScript ES modules. Native buttons supply focus, pressed state and keyboard activation. The immutable task configuration, stimulus generator, scorer, event log and presentation are separate modules. Python can serve the static prototype now. A future Python API can validate and ingest the versioned JSON contract, after consent and access controls are in place. Native controls and a small static grid meet this prototype's rendering needs. Browser clocks and rendering estimates still require device-specific timing tests. [Browser timing reference](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now)

The approved menu, orbit artwork, palette and alien style carry over. A spaceship entrance marks each new briefing and respects reduced motion. Optional English narration reads the visible briefing when browser speech synthesis is available and is cancelled on leaving the briefing. Antenna count, belly pattern, selection border and checkmark provide noncolor cues. During a timed round the grid is stationary, and every selection uses the same visual mark regardless of correctness. Progress and remaining time stay visible. Validate comprehension across ages and languages before choosing a release protocol.

### NOVA and flight scenes

NOVA is an original CSS-animated robot companion with a floating idle pose, blinking eyes, a happy expression and a speaking indicator tied to speech start/end callbacks. Its horizontal assistant panel carries subtitles for the welcome, training, rule briefings, round completion, breaks and final debrief. A separate toolbar labels voice, audio and accessibility controls and displays their states. Voice is opt-in. Replay reads the current subtitle, and mute silences voice and sound. NOVA prefers an installed English voice, favoring enhanced local voices when listed. The browser can offer online voices on devices lacking a local English option. Only generic mission dialogue is spoken. The subtitles stay available when speech is unsupported or fails. [Browser SpeechSynthesis API](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis)

Optional sound and music use an original four-chord ambient loop and transition chimes synthesized with Web Audio. There are no third-party tracks, downloaded audio, microphone permissions or API keys. The base orbit artwork stays in place with a slow star glow. Unscored scenes cover training launch, arrival, travel between planets, rescue after each completed round, mission progress and final celebration. The scene choice and progress use sequence position alone. Skip ends the current scene. The game follows device reduced-motion settings and also lets the player reduce motion in-game. Static versions of the scenes remain available in reduced-motion mode. [Web Audio context](https://developer.mozilla.org/en-US/docs/Web/API/AudioContext/resume) · [Reduced-motion media query](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion)

Transitions never hold the Next button. All ongoing animation, narration and audio output are stopped or hidden before grid preparation. No NOVA controls are present in the scored view. Breaks and transition timings are recorded separately from scored windows.

## Frozen prototype form

| Component | Phase 5.3 varied missions |
| --- | --- |
| Assessment | Four planets, each a block of three 20-second rounds. Each round displays six columns by four rows and allows any search order. The scheduled scored duration is 240 seconds, excluding tutorial, practice, transit and breaks. |
| Mix | Six targets. Eight distractors share only the required antenna count, eight share only the required belly pattern, and two share neither trait. |
| Layout | Root seed 48271. Park–Miller sequence and Fisher–Yates shuffle. Each scored grid has one or two targets in every row and quadrant. The generator tests 32 candidate seeds per round and chooses the first that minimizes repeated target positions. |
| Visual variants | Round, square, triangular, oval, jelly and star creatures. Mint, lilac and peach. Each shape and each present shape-colour pair has one target and three distractors. Each colour has two targets and six distractors. Shape-colour assignments rotate across rounds. |
| Practice | Eight stimuli with a separate seed, no deadline, and feedback outside scored trials. |
| Selection | One click or standard key activation toggles each cell. The deadline freezes the selected set. |
| Breaks and interruptions | Breaks occur between rounds, outside scored time. Stopping, hiding or leaving the page, resizing, or scrolling the active grid out of view interrupts the round and ends the session. A new session starts at the tutorial. |

The default configuration is `astro-rescue-0.3`. Open [fixed-rule comparison](http://127.0.0.1:8000/?mode=fixed) to use `astro-rescue-0.2`, with its original boards, two colours, and Lumen rule on all four planets. Rule order is fixed, so mission order, learning, switching, stimulus salience and fatigue can affect apparent differences between planets. Synthetic balance verifies layout and cue frequencies. Equivalent difficulty across rules, age groups, devices and input methods requires participant validation.

## Evidence boundaries and follow-up

This is a research prototype with no clinical validation, age norms, test–retest reliability estimates or sustained-attention validity evidence. Reading, vision, motor speed, localization, device familiarity and prior exposure may affect measurements. The separate Robots validation recruited ages 6–18 in Spain under a different protocol. Transfer to Indian children or any particular age group requires independent evidence. [Robots validation study](https://games.jmir.org/2026/1/e80441/) · [Dataset report](../research/BALLADEER_RESEARCH.md)

Verify touch targets, antenna and belly legibility, and optional narration on physical devices. Bench-test physical display and input timing before making latency claims, then prespecify age-appropriate comprehension, repeatability and convergent-validity criteria for a separately authorized study. [Feature mapping](GAME_FEATURE_MAPPING.md) · [Event schema](GAME_EVENT_SCHEMA.md)

## Browser checks

To rerun the synthetic browser suite, start a localhost-only server from the repository root using the same command above without `--directory apps/task`. Open `http://127.0.0.1:8000/tests/astro_rescue_browser.html` and leave the page visible. The suite exercises all twelve rounds with an accelerated clock, including task balance, pauses, interruption, deadline exclusion, export replay and viewport sizes. Add `?timing` to also run three real-clock 20-second rounds using synthetic clicks. The page prints browser-level timestamps and countdown samples.

Phase 5.3 passed 17 standard browser checks, including independent scoring for all four rules, each mission's rule check, same-seed replay, and fixed-form scoring and export replay. Every cell position was targeted two to four times across the 12 varied layouts.

Phase 5.3.1 passed 20 standard browser checks and the optional real-clock timing check. The three 20-second rounds retained exactly 20,000 ms of logical scored time, and Edge observed their deadlines 1.6–6.7 ms late. The new tests cover score-independent scene selection, skip and reduced motion, narration fallback, and silence within the scored view. Speech and audio controls were checked with test doubles. Audible voice quality and physical-device timing were outside these tests.

### Phase 5.3.1 alignment and narration review

The original narrator selected an online natural voice before installed voices. It did not detect requests with no start callback, retry a failed provider, or wait for native cancellation to settle before speaking the next cue. The previous version completed an accelerated twelve-round native Edge baseline in this environment with the online voice. The reported round-two cutoff was not reproduced exactly, so its device-specific trigger remains unknown. The no-start and delayed-cancel regression reproduces those failure conditions and verifies recovery. NOVA now uses a single retained utterance, refreshes available voices for each cue, prefers local English voices, and bounds queue and callback waits. It discards stale announcements when entering the scored view, muting, or leaving a scene. Replay stays available after a provider or activation error. [Cancellation behavior](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis/cancel) · [Voice discovery](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis/voiceschanged_event)

The correction was tested at 1024×768, 1366×768 and 1920×1080, at 820×1180 tablet size, and in 390×700, 320×568 and 667×375 mobile layouts. Twenty-one standard Edge checks passed. The native suite with `?voice-native&real-clock` ran all twelve unaccelerated 20-second rounds. It verified word-boundary callbacks for welcome, tutorial, practice, each planet's briefing, the round announcements, break and final debrief, and a completed replay. All 240 seconds of logical scored time were preserved. A separate isolated Edge playback showed a normalized Windows output peak of 0.757 during NOVA's native speech, from a silent baseline. This verifies an output audio signal. Physical speaker quality and the reported device remain outside this test.

The Phase 5.2 Windows headless Edge 158 run passed 15 standard checks and the optional timing check on the fixed-rule prototype. The tested viewports were 1000×700, 390×700, 320×568 and 667×375 CSS pixels. In the stress case the injected 700 ms preparation delay preserved the full response window, and a click received about 120 ms after the deadline was excluded. The visibility test used a simulated hidden-tab event.

| Browser-level measurement | Three real-clock rounds, synthetic clicks |
| --- | --- |
| Logical round duration | 20,000 ms each. Each sampled countdown began at 20 and reached 19 in its initial sample window. |
| Hidden-grid preparation to onset marker | 3.7–13.0 ms |
| Compatible animation-frame timestamp to onset marker | 7.7–8.3 ms across two rounds. One round had no compatible timestamp pair. |
| Scheduled deadline to timeout handling | 3.1–9.2 ms |
| Event creation to handler receipt | Mean 0–0.025 ms per round across four synthetic clicks each. |

These observations describe one browser configuration and test run. They do not measure physical display onset, touch, mouse or keyboard hardware latency.
