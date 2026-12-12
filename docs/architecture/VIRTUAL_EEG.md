# Virtual EEG acquisition

The monitor streams synthetic EEG-like waveforms to exercise the existing Phase 4 pipeline. It uses no recordings, participant labels, trained model artifacts or physical sensors. The monitor and API run on the local machine.

## Run the monitor

From the repository root, use the existing Python 3.12 environment and Phase 4 EEG dependencies.

```powershell
& .\.venv\Scripts\python.exe -B scripts/run_virtual_eeg.py
```

Open [the local monitor](http://127.0.0.1:8760/), choose the sample rate, duration and scenario, then select **Connect** and **Start**. The normal case typically needs about seven seconds before a complete window clears the filter-edge guards. **Stop** finalizes the current acquisition while keeping the source connected. **Disconnect** also ends the current acquisition. The monitor keeps the most recent acquisition in memory until the next start. To change the port, pass `--port 8761`.

## Acquisition and pipeline

```mermaid
flowchart LR
    S["Seeded virtual source"] --> P["Timestamped EEGSample packets"]
    P --> W["Phase 4 preprocessing and quality assessment"]
    W --> F["Phase 4 window features and recording aggregation"]
    P --> A["Local JSON API"]
    W --> A
    F --> A
    A --> M["Virtual EEG monitor"]
    A --> U["Suha's website via local relay"]
```

- The source implements `AcquisitionSource` in `qraftnet.acquisition.virtual`. It exposes metadata, provenance, lifecycle state, connect/disconnect, start/stop and a nonblocking `read()` that drains due packets. Each packet carries a sequence and the Phase 4 `EEGSample`. Future source adapters can implement this boundary and supply their own validated metadata and preprocessing settings.
- The simulator is pull-paced against a monotonic clock. Each scheduled tick has a zero-based sequence, a timestamp in seconds elapsed since acquisition start and a modulo counter. A request drains the ticks due at that time. Sampling and noise remain reproducible regardless of polling cadence. The CSV loader continues to serve archived BALLADEER recordings. The simulator enters the pipeline at the loader's shared sample boundary.
- Defaults are four channels at 128 Hz for 20 seconds, seed 42, and 2 µV standard deviation of Gaussian noise. Frequencies are 2, 6, 10 and 20 Hz. Amplitudes are separately configurable in that order. API limits are 1–16 channels, 81–512 Hz and 1–420 seconds within a 61,440-sample session budget. The standalone form allows up to 120 seconds. The lower rate bound preserves Phase 4's 40 Hz band.
- Faults run in half-open intervals `[start_s, start_s + duration_s)`. `interruption` drops every packet in the interval and `drop_samples` drops the first and every configured `every`th packet in the interval. `flat` sets selected channels to zero and `missing_channel` marks selected values unavailable. Omitting the channel list applies a channel fault to all channels. The monitor also offers manual disconnect and high-noise presets.
- Phase 4 uses 4-second windows, 50% overlap and 1-second filter edge guards. The synthetic adapter supplies its own gap threshold and counter modulus. Whole-packet drops split spans, so a short fragment can produce zero candidate windows. The API reports missing packet counts and short spans alongside valid and rejected window counts. Usable coverage refers to received rows. Latest valid features may predate a fault. Check the feature window timestamp and session state.
- Live quality and features are provisional. About once a second, the service reruns the offline filter on the latest 20 seconds of received data by nominal sample time. On completion or stop it analyzes the entire acquired session. Preview window counts describe the trailing slice and can change as it moves. Recording medians use the Phase 4 minimum of three finite windows per feature. Unsupported values serialize as JSON `null`.
- Synthetic data always yield `model_compatible: false` and `prediction: false`. The existing recording-level inference gate independently rejects the synthetic origin. A physical adapter will need its own device, channels, units, reference, timing and compatibility validation even if its nominal rate matches EPOC X.

## Website integration

Suha's website can read **`GET /api/eeg/v1/state`** from a local server-side relay. Forward only the required routes to `http://127.0.0.1:8760` and expose them to the website on its own origin during local development. The monitor itself binds to loopback. Browsers using a different origin should use the relay rather than fetching this port directly.

| Field | Contents |
| --- | --- |
| `schema`, `source`, `connection` | Version, origin, display label, device, ordered channel names, sample rate, units, clock and connection state |
| `session` | Random or client-supplied anonymous session UUID, acquisition status, planned duration and scheduled/received/missing counts |
| `timing` | Simulator clock epoch ID, monotonic observation time and acquisition start on that clock |
| `latest_samples` | Most recent two seconds by sample sequence, with `timestamp_s` and `values_uv` in native channel order. Missing packets leave a sequence gap. A missing channel cell is `null`. |
| `quality` | Analyzed and usable sample counts, valid and rejected windows, categorized reasons, provisional status and preview span |
| `features` | Channel-major matrices, ordered feature names, latest valid window bounds and a finalized recording summary with support counts when available |
| `availability`, `compatibility` | Independent flags for live samples, extracted features and prediction, plus model compatibility and a reason |

Poll around every 250 ms for display. Treat `(session.id, sequence)` as a sample key because successive responses overlap. Track `availability.live_signal` separately from the presence of retained history. Quality and feature fields can be `null` before analysis. The stream timestamp is session-relative and cannot align independent device clocks by itself.

The monitor uses JSON `POST` routes under `/api/eeg/v1/` for `connect`, `start`, `stop` and `disconnect`. The `start` route accepts acquisition settings and optional `session_id` as a canonical UUID4. The `stop` route accepts optional `session_id` to scope the operation. [Coordinated game demo](DEMO_INTEGRATION.md)

```json
{
  "rate_hz": 256,
  "duration_s": 20,
  "channels": ["SIM-A", "SIM-B", "SIM-C", "SIM-D"],
  "seed": 42,
  "noise_uv": 2,
  "band_amplitudes_uv": [12, 9, 25, 7],
  "faults": [{"kind": "flat", "start_s": 8, "duration_s": 4, "channels": ["SIM-B"]}]
}
```

## Verification and scope

```powershell
$env:PYTHONPATH = 'src'
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_virtual_eeg.py -v
```

Tests exercise seeded pacing, known frequency peaks, live availability, stop and reconnect, normal quality and features, noise, packet loss, gaps, flat and missing channels, invalid settings, the HTTP contract and synthetic inference rejection. The service supports one bounded in-memory acquisition at a time. A paused browser can miss recent packets from the API response. The full synthetic source remains in memory for the final summary. Archived replay is an explicit localhost option with its own provenance. Real devices, cross-device synchronization, deployment of Suha's website and scientific validation remain separate work. [BALLADEER replay](BALLADEER_EEG_REPLAY.md)
