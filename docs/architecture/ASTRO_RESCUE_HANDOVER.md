# Astro Rescue integration handover

Serve the game from the repo root in the existing Python environment:

```powershell
& .\.venv\Scripts\python.exe -B -m http.server 8000 --bind 127.0.0.1 --directory apps/task
```

Open [the varied-rule game](http://127.0.0.1:8000/), [the fixed-rule comparison](http://127.0.0.1:8000/?mode=fixed) or [the local feature extractor](http://127.0.0.1:8000/analysis/). Save an Astro Rescue demo log from the debrief. To replay it independently:

```powershell
& .\.venv\Scripts\python.exe -B scripts/extract_astro_rescue_features.py <demo-json-path>
```

| Consumer | Provided now | Needed before integration |
| --- | --- | --- |
| Behavioural analysis | Schema 2 and 3 exports, a frozen protocol manifest and replayable round, mission and session features. Fixed and varied modes have separate version IDs. | Keep mode and rule in analyses. Preserve status and missing metrics from incomplete rounds. |
| Capture coordinator | A random playthrough `sessionId`, ordered event sequence, browser-clock origin, scoped stimulus IDs and replayable boundary markers. A same-page listener can subscribe to `astro-rescue:anchor`. | Bind the game session to a separately permitted study session. Keep the game UUID distinct from the participant pseudonym and store consent outside the game. |
| Webcam and EEG adapters | Browser timestamps for session/round boundaries and the event sequence for joining anchors. | Capture paired reference and device timestamps, estimate offset/drift with residual checks on the intended setup, and validate physical onset and input timing. Buffer live markers with explicit drop tracking and reconcile them against the export. |
| Database and reporting | A session identifier, mode, raw events, versioned features and reproducible ordering. | Ingest only consented data, preserve immutable source and versioned derivatives, enforce session and stream scoping, and deduplicate retries by session and sequence. An identical retry may be idempotent. Conflicting contents for the same key require review. |
| Future synchronized analysis | Sufficient keys to address game observations within a playthrough. | Align valid clock epochs before enabling any joins or windows. Hold unsynchronized or partial streams out of fused features until independent validation and approval. |

Use `(sessionId, seq)` to identify gameplay events and `(sessionId, roundId, itemId)` to identify a displayed cell. `stimulusId` is the round and item pair encoded as a string. Resolve the full stimulus traits using the recorded round seed and layout with `makeBoard` in `apps/task/protocol.js`. The independent Python replay reconstructs the target mask for scoring. Scope exports to a single browser document and playthrough. New loads and restarts establish a new capture origin. The browser clock origin is not a UTC timestamp. Cross-device alignment and physical onset are open verification gates. [Event contract](GAME_EVENT_SCHEMA.md) · [Project data flow](DATA_FLOW.md)

## Research boundaries

- **Retrospective BALLADEER:** use historical Attention Robots exports within the archived task, with their own eligibility, labels and timing constraints. The `maxBots` triplet relation reproduces those archived speed fields.
- **Live Astro Rescue:** preserve the current participant's observed browser events, rule, round and protocol version. The checked fixtures are synthetic demo sessions and establish software behavior.
- **Cross-game validation:** hits and error counts have conceptually related definitions. Working speed, interaction rate and response timing require separate measurement definitions and prospective paired validation before any feature or model transfer. Clinical validity is outside this verification. [Phase 5.5 compatibility findings](../research/BALLADEER_ASTRO_RESCUE_COMPATIBILITY.md)

## Verification scope

- The browser suite exercises both complete twelve-round modes, rule checks, NOVA presentation, optional breaks, restart, JSON export and malformed or interrupted session handling.
- The browser parity fixture set contains eight cases, including full browser exports for both modes and partial or interrupted evidence. Python and browser agree on extracted values within the documented floating-point tolerance. Deliberately mismatched event IDs and clock anchors are rejected.
- Three real-clock Edge rounds each retained exactly 20,000 ms of logical scored time. The browser observed the deadlines 0.2–8.4 ms after the scheduled ends. These measurements describe the test browser and synthetic inputs. [Feature extraction and parity check](GAME_BEHAVIOUR_FEATURES.md)

## Presentation and narration

- NOVA's bottom-right settings open from the robot icon and close on Escape or scene changes. Voice, replay, sound and music, mute, and reduced motion are available outside scored rounds. Dialogue remains visible when speech is unavailable. The transition skip button remains accessible with settings closed.
- Mission completion cues use the identity of the timed round that just ended. The farewell and celebration require all planned rounds to have timed out and the replayed session to confirm completion. Nebula rounds 2 and 3 have separate expected cues in the browser tests.
- Arrival, hyperspace, rescue and celebration use the destination, round and progression already recorded in presentation events. These animations are independent of score. Presentation events remain distinct from acquisition anchors and feature inputs. The scored view removes NOVA and the scenes and cancels speech and sound before revealing the grid.
- To run the full native voice regression, serve the repository root, open `/tests/astro_rescue_browser.html?voice-native&real-clock` in Edge, and activate **Run native voice regression**. The test requires a working English speech provider and verifies native speech callbacks. Confirm playback and accessibility separately on the intended devices.

The local integration demo uses the existing playthrough start anchor and the new `astro-rescue:session-finalized` event. The event carries a detached copy of the game export at debrief. The surrounding page handles acquisition and session assembly. [Integrated launch and session contract](DEMO_INTEGRATION.md)
