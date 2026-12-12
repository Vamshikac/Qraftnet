# Astro Rescue and virtual EEG integration demo

## Launch for the December 14 review

From the repository root, start the existing virtual EEG server in the Python 3.12 environment.

```powershell
& .\.venv\Scripts\python.exe -B scripts/run_virtual_eeg.py
```

Open [the integrated demo](http://127.0.0.1:8760/integration/). Use one demo tab per server. Leave **Use simulated EEG** checked, play the existing tutorial and practice, then start the rescue route. Simulator acquisition begins at the game's `session_start` anchor after practice. Complete the four planets and wait for **Session summary ready**, then select **Download session summary** or open **Session summary JSON**. The twelve scored rounds take four minutes, plus briefings and breaks. Keep the game visible and avoid resizing during a scored round. For a game-only fallback, uncheck **Use simulated EEG** before starting. The separate [virtual EEG monitor](http://127.0.0.1:8760/) can inspect the same acquisition. Use only the integrated page to control it during a demo.

## Lifecycle and timing

```mermaid
sequenceDiagram
    participant G as Astro Rescue
    participant C as Demo coordinator
    participant E as Virtual EEG API
    G->>C: session_start with anonymous UUID
    C->>E: connect and start with the same UUID
    E-->>C: Acquisition state and monotonic timestamps
    G->>C: session-finalized with replayable export
    C->>E: stop scoped to UUID
    E-->>C: Final QC, features and timing
    C-->>C: Replay game and build versioned summary
    C-->>G: Summary available in demo page
```

The game owns the random UUID4. On the existing `astro-rescue:anchor` event for `session_start`, the coordinator calls `POST /api/eeg/v1/connect` and `POST /api/eeg/v1/start` with `{"session_id":"<game-uuid>","duration_s":420}`. The existing simulator defaults supply 128 Hz and four channels. The emulator stops when the game completes or stops early. It can expire first after seven minutes, in which case its completed snapshot still identifies the shorter acquisition. The standalone waveform monitor remains available and its original controls and defaults are preserved.

The added `astro-rescue:session-finalized` event is emitted once from the game window with a detached copy of its existing JSON export. This occurs after the final score is built, on both completed and operator-stopped sessions. The coordinator calls the same simulator `stop` route with the session ID. The server rejects a mismatched stop with HTTP 409, and a busy simulator leaves the game running on its own. A page exit sends a best-effort scoped stop. The simulator's duration cap remains the fallback when a browser closes before a response or export is possible.

The browser stores API send and receive times in the game's `performance.now()` domain. The simulator returns its process clock ID, monotonic observation time and acquisition start time. From a probe with browser times $b_0,b_1$ in milliseconds and simulator time $s$ in seconds, the estimated offset is $s-(b_0+b_1)/2000$. The coordinator uses the compatible probe with the shortest round trip. It adds that offset to each game anchor's browser time in seconds, then subtracts simulator acquisition start. It reports the round trip, its half-width, probe count and spread. If probe offset intervals disagree by more than the 5 ms software consistency allowance, raw game anchors are retained and mapping is withheld. Tests with accelerated game time exercise that failure path.

Mapped anchors describe the software relationship to the nominal acquisition schedule. A round onset inside the schedule does not guarantee a received sample at that instant. The software probe does not establish common EEG and game exposure, physical onset, drift or validation of cross-stream windows. This demo exports full-session features and retains separate game and EEG times.

## Website and database handoff

The same-origin demo window exposes:

- `qraftnetDemo.activeSessionId()` returns the running game's anonymous UUID, or `null`.
- `qraftnet:session-start` carries `detail.session_id` on that window.
- `qraftnetDemo.latestSummary()` returns a detached copy of the latest finalized summary, or `null`.
- `qraftnet:session-summary` carries the same versioned JSON as the download. A website using a same-origin iframe can listen on its `contentWindow`. A separately hosted browser application needs a local same-origin relay or a reviewed transport.

The summary schema is `qraftnet-demo-session-v1` with `purpose: "local_integration_demo"`. A future demo database can key documents by `(schema, session_id)` and keep incompatible source records separate.

| Field | Contents |
| --- | --- |
| `session_id`, `status` | Game-owned UUID and replayed completion status |
| `modalities.behaviour` | Astro Rescue feature schema, availability, protocol and replayed features, including completed-only outcomes and incomplete evidence |
| `modalities.eeg` | Synthetic provenance, compatibility, availability and reason, plus matching acquisition metadata, signal quality and features when available. A retained preview after a failed stop remains provisional. |
| `modalities.webcam` | Optional observation availability, provenance schema, compatibility status and derived numeric observations when supplied |
| `timing` | Game clock and anchors plus the estimated software relationship to the matching simulator schedule when valid |
| `prediction`, `limitations` | Prediction unavailable, with the demo's validation limits |

The summary contains no raw camera data, raw EEG waveform or participant identifiers. The game can still download its original replay log separately. The export has no live prediction. The Phase 7 BALLADEER experiment and its retrospective results remain separate. [Retrospective evaluation](../experiments/BALLADEER_BEHAVIOURAL_AND_FUSION.md)

### Optional webcam input

The demo does not request camera permission. When Suha's adapter is ready, it can call `qraftnetDemo.submitWebcamSummary(input)` on the same-origin demo window while the matching session is active. Pass `null` to clear observations. An empty metric list reports unavailable. Omit the call when there is no camera adapter. The webcam's unevaluated status is independent of the retrospective EEG and behaviour model gates.

```json
{
  "schema": "qraftnet-webcam-summary-v1",
  "session_id": "<active game UUID>",
  "metrics": []
}
```

Each nonempty metric must be a documented derived observation with unique `name` (lowercase identifier), finite numeric `value` and a short `unit`. The demo accepts up to 32 metrics and rejects a foreign session ID. No camera alignment or accuracy validation is performed. Webcam and application development remain on Suha's separate branch.

## Reproduce the end-to-end checks

```powershell
& .\.venv\Scripts\python.exe -B scripts/run_virtual_eeg.py --port 8762 --browser-tests
```

Open [the integration browser test](http://127.0.0.1:8762/tests/demo_integration.html). It plays all twelve rounds with an accelerated game clock while acquiring real-time synthetic EEG. Add [`?real-clock`](http://127.0.0.1:8762/tests/demo_integration.html?real-clock) to run all 240 scored seconds against the real software clocks. The tests check common IDs, one final summary, playable fallback when another acquisition owns the simulator, replayed behavioural outcomes, EEG quality and features, timing, unavailable webcam and withheld predictions. Keep the test visible and run only one browser test per server.

The real-clock Edge run verified 38 mapped game anchors, all twelve round starts within the nominal acquisition schedule, and 118 usable simulated EEG windows. The accelerated run retained the raw game anchors and withheld the mapping because the clocks disagreed.
