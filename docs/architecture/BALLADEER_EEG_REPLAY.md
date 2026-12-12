# Phase 8.2 BALLADEER EEG replay

The local replay adds recorded waveform playback to the original virtual EEG monitor. It reads the installed BALLADEER release through the Phase 4 ingestion adapter. The monitor keeps the synthetic source and explicitly lists physical EEG as unavailable.

## Launch for the review

From the repository root, set the path to the extracted directory containing `users_demographics.json`, then run:

```powershell
$dataset = Read-Host 'Path to the extracted BALLADEER release'
& .\.venv\Scripts\python.exe -B scripts/run_virtual_eeg.py --balladeer-dataset $dataset
```

Open [the local monitor](http://127.0.0.1:8760/). Select **Archived BALLADEER replay** and a numbered recording, then select **Connect** and **Start**. The monitor defaults to a choice with a verified historical game summary when one exists. **Stop** finalizes the observed prefix. Let playback reach the final sample for a complete recording summary. A new start begins at the first archived sample. Switch sources only while the simulator is idle. For the synthetic-only workflow, omit the dataset option. [Virtual EEG monitor](VIRTUAL_EEG.md)

If the page loads but reports **Monitor unreachable**, check the [local replay catalog](http://127.0.0.1:8760/api/eeg/v1/replay-catalog). A 404 indicates the wrong server or an older monitor process. Stop the existing monitor before restarting with the dataset option. The current server refuses a second listener on the same port.

The opted-in catalog currently supports Attention Robots Desktop, Emotiv EPOC X, 128 Hz, native 14-channel order, and the monitor's local playback budget of 61,440 sample rows and 420 seconds. The catalog uses randomly ordered labels and per-process opaque recording tokens. The recording file, participant key, session folder, assessment and recruitment group are omitted from the monitor interface. Original epoch timestamps remain in sample responses as requested, so treat playback and its API as private. Use localhost only and keep the archive, recordings and sample responses outside Git and external services.

## Playback and feature provenance

- The loader reads the native scalp values without filtering, resampling, interpolation, rereferencing, or rewriting the source. A malformed sample, unexpected row count, backward or duplicate primary timestamp, or oversized recording prevents playback.
- The archived primary `Timestamp` is retained as `timestamp_s`. Where available, the export's `OriginalTimestamp` is retained separately as `original_timestamp_s`. The original device sample counter remains `counter`. Device, units, reference status, original clock domain, channel names, auxiliary column metadata and expected rows are retained. No unrelated auxiliary signal is replayed.
- The emission schedule uses `playback_elapsed_s = timestamp_s − first_timestamp_s`. It drains due samples on the local monotonic clock at original cadence, retaining timestamp jitter and recorded gaps. Browser polling batches may vary. Playback timing describes software delivery, and recorded timestamps describe the historical stream. The monitor plots on the playback timeline, breaks the line at discontinuities, and explicitly labels per-channel display centring. The API values stay untouched.
- The preview uses the last 20 seconds. On stop or completion, the same Phase 4 settings, window quality checks and feature extraction run on the accumulated prefix or full recording. Use the `session.status` field to distinguish them. Native timing or counter gaps break filter spans. Missing packet totals are left unknown for replay, with observed gaps and counter discontinuities reported in quality diagnostics.

## Historical pairing and live-session separation

The monitor shows past gameplay only when the previously verified Robots summary has the same participant, task and exact archived session folder. This catalog attaches the Phase 7.1 verified definite-assessment summaries without exposing the assessment itself. The historical API provides working speed, omissions, commissions and available hits. A session-folder match provides coarse evidence. It does not establish sample-to-stimulus alignment. [BALLADEER pairing research](../research/BALLADEER_RESEARCH.md)

Astro Rescue uses only the synthetic start route. Archived replay allocates a separate UUID on the server and refuses caller-supplied live session IDs. If replay is occupying the device, Astro Rescue continues with EEG unavailable. A scoped live stop cannot stop another acquisition. Synthetic sessions clear the retained archived metadata when they start. The replay monitor provides descriptive observations. It never loads a classifier, and the existing inference gates are unchanged. Any future model demonstration requires the original compatibility and quality checks and must be labelled historical and clinically unvalidated.

| Interface | Contract |
| --- | --- |
| `GET /api/eeg/v1/replay-catalog` | Returns opaque recording choices and the verified-game-availability flag. An unset dataset returns an empty list. |
| `POST /api/eeg/v1/replay` | Takes only `{"recording_id":"<catalog token>"}`. The server must be connected and idle. |
| `GET /api/eeg/v1/state` | Uses the existing state schema. Archived source kind is `balladeer_lossless_replay`, with distinct playback clock metadata, native sample times, quality and features, and optional `historical_game`. |
| `POST /api/eeg/v1/stop` | Stops the current replay and finalizes the observed prefix. An optional session UUID scopes the stop. |

## Verification

Run the replay-specific Python checks in the existing environment:

```powershell
$env:PYTHONPATH = 'src'
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_eeg_replay.py -v
```

For the browser isolation regression, add `--browser-tests` to the server command and open [the archive-busy integration test](http://127.0.0.1:8760/tests/demo_integration.html?archive-busy). This plays the complete synthetic integration demo and then verifies that a second game leaves independent archive playback untouched. Run this in a dedicated server instance with no other active session.

The local run found 71 catalogued recordings and 59 verified historical gameplay pairs. One full real-clock Edge run delivered all 37,893 declared rows over 295.882 seconds, with 138 usable and 9 rejected windows. A separate full-recording comparison reproduced all offline Phase 4 medians and support counts exactly and left the source file checksum unchanged. All 78 Python tests, 26 standalone Astro Rescue browser checks and the archive-occupied integration regression passed.
