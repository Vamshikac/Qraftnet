# Astro Rescue game design

## Play the local prototype

From the repository root, run the following in the existing Python 3.12 virtual environment. Open [Astro Rescue on localhost](http://127.0.0.1:8000/) in a desktop browser.

```powershell
& .\.venv\Scripts\python.exe -B -m http.server 8000 --bind 127.0.0.1 --directory apps/task
```

Use the interactive tutorial, complete the untimed practice, read the briefing, and start the timed rescue. At the end, download the synthetic demonstration log or return to orbit. The game uses local assets and records no personal fields. All scoring and event capture run in the browser. Logs live in memory until restart or page closure. Use only synthetic sessions for this phase and keep downloaded logs out of Git.

## Design and framework

Astro Rescue is an original selective visual search task for a planned age range of 6–12. A child plays an explorer rescuing stranded creatures on Planet Lumen. The mission asks for two antennae and a striped belly. A short interactive tutorial checks recognition, and an untimed practice board checks selection and correction before the assessment grid appears.

Use browser-native HTML, CSS, and JavaScript ES modules. Native buttons supply focus, pressed state and keyboard activation. The immutable task configuration, stimulus generator, scorer, event log and presentation are separate modules. Python can serve the static prototype now. A future Python API can validate and ingest the versioned JSON contract, after consent and access controls are in place. Native controls and a small static grid meet this prototype's rendering needs. Browser clocks and rendering estimates still require device-specific timing tests. [Browser timing reference](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now)

The menu features original orbital artwork, a mission destination, and a brief entrance transition that respects reduced-motion settings. The scored board uses static original mint and lilac creatures. Antenna count, belly pattern, and the selection border and checkmark provide noncolor cues. During the timed block, selection feedback marks pressed state only. The timer marks remaining time without flashing. There are no correctness hints, rewards, decorative movement or audio during the scored grid. The prototype uses short English instructions. Future briefings can offer optionally narrated instructions with equivalent text and standardized practice. Save ambient animation, optional effects, and rewards for the menu, transitions, and results. Validate comprehension across ages and languages before choosing a release protocol.

## Frozen prototype form

| Component | Phase 5.1 |
| --- | --- |
| Assessment | One 45-second block, six columns by four rows. All cells appear together and can be selected in any order. |
| Mix | Six targets. Eight distractors share the antenna count only, eight share the striped belly only, and two share neither trait. |
| Layout | Seed 48271. Park–Miller sequence and Fisher–Yates shuffle. Two palettes are balanced within each category, so palette alone provides no target clue. |
| Practice | Eight stimuli with a separate seed, no deadline, and feedback outside scored trials. |
| Selection | One click or standard key activation toggles each cell. The deadline freezes the selected set. |
| Interruption | Stopping, hiding or leaving the page, resizing or letting the board move out of view interrupts the block. The prior log stays in memory if the page remains available. A new session starts at the tutorial. |

Change block duration, seed, dimensions and quotas through `apps/task/protocol.js`. Version any protocol changes. A different seed reproduces its own layout. Fixed counts constrain difficulty proxies; individual locations, visual clutter and screen geometry can still affect difficulty. Seeds and device configurations require equivalence testing before they can be pooled. Changing input modality can also change performance. Test keyboard, touch and mouse separately, including zoom and age-appropriate hit targets.

## Evidence boundaries and Phase 5.2

This is a research prototype with no clinical validation. The single short board demonstrates the visual-search procedure, with no evidence yet for test–retest reliability, age norms, or sustained-attention validity. Reading, vision, motor speed, localization, device familiarity and prior exposure may affect measurements. The separate Robots validation recruited ages 6–18 in Spain under a different protocol. Transfer to Indian children or any particular age group requires independent evidence. [Robots validation study](https://games.jmir.org/2026/1/e80441/) · [Dataset report](../research/BALLADEER_RESEARCH.md)

For Phase 5.2, first verify replay and display/input latency across supported browser and device combinations, plan equivalent seed forms, and check age-specific comprehension and ceiling/floor risks. Prespecify repeatability and convergent-validity criteria before any separately authorized participant study. Keep the prototype's behavioral features out of existing EEG models. [Feature mapping](GAME_FEATURE_MAPPING.md) · [Event schema](GAME_EVENT_SCHEMA.md)

## Browser checks

To rerun the synthetic browser suite, start a localhost-only server from the repository root using the same command above without `--directory apps/task`. Open `http://127.0.0.1:8000/tests/astro_rescue_browser.html` and leave the page visible. The suite exercises the scoring and event modules plus the playable tutorial, practice, selection, interruption, export replay, restart and automatic timeout with an accelerated test clock.
