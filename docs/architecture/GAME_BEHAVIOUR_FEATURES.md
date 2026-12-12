# Astro Rescue behavioural feature extraction

Phase 5.4 extracts descriptive features from Astro Rescue demo exports on the local workstation. The analysis page is separate from the game. It reconstructs each grid using the saved seed and replays raw gameplay events through the existing scorer. It disregards browser-derived totals and presentation events. Extracted files contain summary measurements and no raw toggle stream or participant identifiers.

## Run locally

From the repository root:

```powershell
& .\.venv\Scripts\python.exe -B -m http.server 8000 --bind 127.0.0.1 --directory apps/task
```

Save a demo log from the game's debrief, then open [Behavioural features](http://127.0.0.1:8000/analysis/). Select the log and choose **Download features**. The file stays in the browser and is processed without a network upload, browser storage or external dependencies. Keep the exported features and original logs outside Git.

The reusable browser module and independent Python extractor both accept the fixed-rule schema 2 (`astro-rescue-0.2`) and varied-mission schema 3 (`astro-rescue-0.3`). The Python extractor uses only the standard library and regenerates target positions from the saved seeds. The legacy single-block schema 1 and historical BALLADEER CSVs require separate adapters. Both implementations check the manifest, stored rule definitions, event scope and ordering, progression, deadlines and item IDs. A supplied session status must match replay. When Phase 5.6 capture metadata is present, both extractors validate it and carry through the playthrough UUID as `session_id`. [Capture contract](GAME_EVENT_SCHEMA.md)

```powershell
& .\.venv\Scripts\python.exe -B scripts/extract_astro_rescue_features.py <demo-json-path>
```

The command writes the feature document to standard output. The browser suite's `?parity` mode makes synthetic source/expected pairs available as `window.astroBehaviorParity`. Save that array as JSON outside tracked files and set `ASTRO_BROWSER_PARITY` to its path to enable the independent comparison in the Python tests. The comparison uses exact categorical and count values and a tolerance of 10⁻⁸ for floating-point features.

## Feature contract

The versioned JSON (`astro-rescue-behavior-1`) contains one session summary, nested mission summaries and one record per planned round. It retains the source protocol version, mission keys, rule IDs, and round seeds so different conditions can be kept separate.

| Feature | Definition and unit |
| --- | --- |
| Planned vs. completed coverage | Counts of completed, interrupted, unfinished and unstarted rounds. Planned and scored durations are in milliseconds. Scored duration sums the scheduled windows of completed rounds. |
| Hits, omissions, commissions, correct rejections | Counts using the final selection at the deadline. Correct rejections count distractors outside the final selection, including corrected picks. |
| Hit, omission and commission rates | Hits or omissions divided by presented targets, and commissions divided by presented distractors. Session and mission rates pool counts before dividing. |
| Selection precision | Hits divided by all final selections, undefined when there are no final selections. |
| Interaction and corrections | Counts of distinct touched cells, selection actions and deselection actions. Interaction rate divides summed distinct touches per round by scored time in minutes. |
| First target selection | The first selection of each distinct target, including targets later deselected. Timing is measured in milliseconds from the round's estimated browser grid onset to input receipt. |
| First interaction | Latency in milliseconds to the first accepted action in each completed round, regardless of the selected stimulus. |
| Timing summary | Count, mean, median, sample standard deviation and interquartile range (linear interpolation at the 25th and 75th percentiles). Standard deviation and IQR remain undefined with fewer than two values. |
| Quality context | Onset availability, interruption reason, observed toggle and input-timestamp counts, and prepare-to-onset, frame-to-onset and timeout delay in milliseconds. The session reports closed and open break counts and known closed-break time. |

Only completed rounds contribute to feature metrics. An interrupted or unfinished round can retain descriptive quality observations if it started. Groups with zero completed rounds have null metrics. A completed round with zero interactions has measurable omissions and a rate of zero, with undefined response latencies. An open break contributes to the open count and has no invented duration.

## Interpretation

Latency includes search and motor time and uses browser input-receipt timestamps. It is distinct from a physical stimulus-to-response latency. Round outcomes may reflect stimulus salience, rule switching, fatigue, practice or input method. Separate protocol versions and examine mission-level results. Astro Rescue's interaction rate measures distinct touches, and the mapping from BALLADEER `maxBots` to working speed remains unresolved. The output provides no diagnosis, model estimate or multimodal result.
