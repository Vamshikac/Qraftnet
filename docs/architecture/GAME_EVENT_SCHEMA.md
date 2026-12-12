# Astro Rescue event schema v3

The varied-mission export contains `schemaVersion: 3`, `purpose: "synthetic_demo"`, the complete `protocol` manifest, session `status`, ordered raw `events` and the derived `report`. The manifest includes the protocol version, rule definitions, root seed, planet blocks and each round's ID, rule ID, seed, layout algorithm, colour rotation, quotas, columns and duration. The fixed-rule comparison uses schema 2, and the Phase 5.1 single-block format used schema 1. Tutorial, practice and the mission comprehension checks produce no scored events. Exports carry no participant identifiers, wall-clock timestamp or browser fingerprint.

| Field | Meaning |
| --- | --- |
| `seq`, `tMs` | Contiguous one-based event sequence and milliseconds relative to the monotonic origin for the current playthrough, set on entry or return to the landing page in Phase 5.3.1. Earlier exports used tutorial entry. |
| `blockId`, `roundId` | Configured planet and round keys on round events. Session and break events have a null block key and no round key. |
| `ruleId` | Required on each schema 3 round event and matched against the frozen round config on replay. The report also retains each round's rule ID, including unstarted rounds. |
| `sessionId`, `stimulusId` | Phase 5.6 stamps a random per-playthrough UUID on each gameplay event. Toggle events also carry the stable `roundId/itemId` stimulus key, scoped to that session. |
| `session_start`, `session_end` | Start after practice and final completion or early stop. The ending event carries `status` and an optional `reason`. |
| `pause`, `resume` | Optional break after a completed round and its end. A stopped session can have an unclosed break. |
| `round_prepare` | The hidden grid setup begins. |
| `round_start`, `frameTMs` | The grid is revealed and input enabled from an animation-frame callback. `frameTMs` is that frame's browser timestamp expressed on the same session clock, when available. |
| `toggle`, `itemId`, `input`, `inputTMs` | In-window handler receipt, cell ID, input class inferred from event detail, and the browser event creation timestamp where it can be expressed on the session clock. |
| `timeout` | When the browser noticed the deadline. The logical end is the recorded round start plus planned duration. |
| `interruption`, `reason` | Active round aborted due to `hidden`, `page_exit`, `operator_stop` or `layout_change`. A round may abort before displaying the grid. |

### Capture envelope and live anchors

Phase 5.6 adds a versioned `capture` envelope to new exports in both modes. Its `version` is `astro-rescue-capture-1`. The envelope records `sessionId`, `protocolVersion`, `clock` and ordered `anchors`. The identifier is generated for each playthrough and changes when returning to orbit to start another. It is independent of any future study participant ID.

The clock is `browser-performance` in milliseconds. `clock.originMs` is the document's `performance.now()` reading when the playthrough log was created. For each anchor, `browserMs = originMs + tMs`. Anchors cover session start/end, round prepare/start/timeout/interruption and breaks. Each retains `eventSeq`, `eventType`, block and round keys and `anchorId = sessionId:eventSeq`. A `timeout` anchor marks when the browser detects expiry. The logical deadline remains `round_start.tMs + durationMs`.

A future same-page capture adapter can listen on `window` for `astro-rescue:anchor`. Each event detail includes the anchor, session ID and protocol version. Delivery is asynchronous. Use the recorded timestamp and sequence, and treat listener receipt as a separate measurement. The export anchors remain the authoritative log if a listener misses a marker. Older exports can omit the entire envelope and associated event identifiers. The browser and Python extractors check identity, anchor pairing and timestamps when an envelope is present. They include `session_id` in the feature output when verified.

### Presentation events

Phase 5.3.1 adds an optional `presentationEvents` array on the same monotonic clock. Each `transition_start` and `transition_end` stores `scene`, `blockId`, `roundId` and `tMs`. An end includes `reason` such as `finished`, `skipped`, `reduced_motion`, `hidden` or `navigation`. Reduced-motion scenes have consecutive start/end markers because they show a static image. An export taken while a scene is still playing can contain an open final transition. Breaks continue to use the gameplay event stream's `pause` and `resume` markers. Scoring and raw gameplay replay consume the original `events` array. The optional presentation stream remains separate and older exports can omit it.

## Replay and aggregation

Pass the manifest and raw events to `scoreSession(protocol, events)`. It validates ordered progression, separates breaks and regenerates grids from each recorded seed and layout algorithm. Schema 3 replay checks the rule ID on each round event. The round scorer replays toggles in sequence and uses the final selection set for hits and commissions. A timed-out round counts every presented target in the omission denominator. An interrupted round retains provisional selections and history, with omissions and interaction rate set to null. Unstarted rounds contribute no observations to totals. The session and planet aggregates use completed rounds only.

`interaction_rate` is the sum of distinct cells toggled per round divided by completed time in minutes. A completed round with no clicks has rate zero. `firstTargetSelectionMs` measures handler receipt relative to grid-onset estimate for the first selection of each target, including picks later deselected. `selectionTiming` gives sample count, mean and sample SD in milliseconds, with SD null when fewer than two values are available. Aggregates pool values from completed rounds after subtracting their individual round onsets.

## Timing reliability

The browser's monotonic timer and half-open receipt window control scoring. A late callback cannot extend the eligibility window. Timer text uses the rounded-up seconds remaining rather than decrementing a counter. The round score also derives `prepareToOnsetMs`, `frameLateMs` (frame timestamp to onset marker), `timeoutLateMs` (scheduled end to observation), and `inputQueueMs` (browser event timestamp to handler, where ordered and available).

The frame callback runs before browser repaint, and the event timestamp identifies a browser event. These quantities cannot establish when pixels changed or when physical input occurred. They also cannot align independent EEG or camera clocks by themselves. Main-thread stalls after onset can leave the old display visible briefly after the logical deadline. Inputs received after the deadline remain ineligible. A hidden-tab signal aborts the active round when observed. A crash or closed page can make in-memory logs unavailable. [Monotonic clock](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now) · [Animation frames](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) · [Event timestamps](https://developer.mozilla.org/en-US/docs/Web/API/Event/timeStamp) · [Page visibility](https://developer.mozilla.org/en-US/docs/Web/API/Document/visibilitychange_event)
