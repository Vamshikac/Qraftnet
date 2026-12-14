# QRAFT-Net local demo portal

The Phase 10 portal launches Astro Rescue as a dedicated full-page assessment in the same browser tab. It saves a descriptive session report to local SQLite on request.

## Launch

From the repository root on Windows with Python 3.12 installed:

```powershell
py -3.12 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements/eeg.txt
& .\.venv\Scripts\python.exe -B scripts/run_demo_portal.py --port 8785
```

Open [the local portal](http://127.0.0.1:8785/) in Edge or Chrome. Synthetic and no-EEG modes work without a dataset or a saved research model. The default SQLite path is `tmp/qraftnet-demo.sqlite3`, which Git ignores. Override it with `--db` in the ignored `tmp` directory or at a private path outside the checkout. For optional camera use, run `& .\.venv\Scripts\python.exe -B scripts/setup_webcam_assets.py` once with internet access, then grant browser camera permission. [Webcam setup guide](WEBCAM_OBSERVATIONS.md)

For the separate historical BALLADEER demo, use the extracted release and the optional research dependencies described in the [historical demo guide](../experiments/HISTORICAL_BALLADEER_DEMO.md).

1. Choose **Synthetic EEG**, **Archived BALLADEER EEG replay** or **No EEG**. Physical hardware is unavailable. Synthetic EEG starts after practice. For archive mode choose a numbered recording and select **Start replay**. The monitor shows its live historical waveform and detailed features. Stop replay before switching modes. A playback can be attached to one new game report. Restart replay explicitly before the next game if you want another historical readout.
2. Choose **Open Astro Rescue**. Keep the full grid in view and the tab visible during timed rounds. For optional camera observations, open **Optional webcam setup**, choose **Enable camera**, and grant permission. Sit in a comfortable neutral position, face the screen and choose **Set neutral reference**. Wait for **Neutral position saved** before starting. Stop the camera or close the setup panel to play without it. The mirrored preview is hidden while the game runs and the same stream retains its calibration. The final camera summary is taken before releasing the camera at debrief.
3. At debrief, choose **Review and save report**, then **Save report**. **Saved reports** can reopen the latest 50 summaries. **Print / save PDF** prints the family report. Open **Technical measurements** for the detailed observations and its separate print option. The game and integrated JSON exports remain available at debrief.

An early debrief displays the actual reason and trigger, mission and round, completed count and layout viewport. The game export includes the visual viewport, grid bounds when there was an active round, and the assessment phase. The portal can show the last interruption from the same browser tab. While a grid is active, a visibility change, actual navigation away, resize or clipping still ends the round under its existing rule. **Stop mission** asks for confirmation outside scored rounds on the portal assessment.

The portal uses one local acquisition at a time. Historical playback uses the original Phase 8.2 catalog and retains its native channels, samples and timing in the monitor. Playback has its own opaque UUID and does not synchronize to the current game. Standalone historical replay remains available in the [archive monitor](BALLADEER_EEG_REPLAY.md).

## Website and storage contract

The routes share the same loopback origin. The existing demo bridge publishes the active UUID, the completed `qraftnet-demo-session-v1` summary, and the optional webcam handoff. They are described in the [integration contract](DEMO_INTEGRATION.md).

| Method and route | Contract |
| --- | --- |
| `GET /` | Portal, report history and printable report view |
| `GET /assessment/` | Full-page Astro Rescue with the existing EEG and webcam adapters |
| `GET /integration/`, `/game/`, `/webcam/`, `/monitor/` | Approved demo modules served locally |
| `GET /api/eeg/v1/state` | Existing virtual EEG availability, quality and compatibility contract |
| `GET /api/eeg/v1/replay-catalog`, `POST /api/eeg/v1/replay` | Existing read-only catalog and replay routes |
| `POST /api/demo/v1/reports` | Accepts a finalized demo summary as JSON up to 512 KiB. Returns `201` for a new report or `200` for an exact normalized repeat. A changed report for an existing UUID returns `409`; invalid input returns `400`. |
| `GET /api/demo/v1/reports` | Latest 50 saved report headers, newest first |
| `GET /api/demo/v1/reports/<session_id>` | Saved `qraftnet-demo-report-v1` object, or `404` for an unknown ID |

The report includes the game UUID and scores, selected source, EEG quality and a compact feature summary, optional webcam measurements, and software timing. It shows channel averages of spectral entropy and relative theta, alpha and beta power in the most recent valid window. Detailed per-channel EEG features remain in the monitor. If archive mode was selected, the server can attach a separate historical snapshot matched by the portal-started playback UUID at save time. The archive section uses the numbered label and opaque playback UUID and describes a preview if the replay is still running. Archive values never enter the live EEG field or the time mapping. SQLite excludes waveform samples, feature vectors, images, landmarks, raw game events, exact capture anchors and predictions. Keep the database and screenshots local.

## Verification commands

```powershell
$env:PYTHONPATH = 'src'
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
.\.venv\Scripts\python.exe -B scripts/run_demo_portal.py --port 8781 --db tmp/portal-test.sqlite3 --browser-tests
```

In a separate browser tab open `http://127.0.0.1:8781/tests/demo_portal.html?camera&real-clock` for the 240-second scored session with a generated webcam stream. Use `?archive` with a configured dataset to verify genuine archive playback, or `?no-eeg` for the no-EEG path. Use a separate database and port when running variants concurrently.

Use `?camera-native&real-clock` to run with a real local camera. Click **Enable the camera for this local test** and allow camera access. The regression saves derived observations to the test database and releases the camera at debrief. Use `?no-eeg&interrupt` to exercise scored-grid resize diagnostics and `?no-eeg&operator-stop` to exercise cancellation and confirmation before round one. The automated browser or manual tester controls viewport and zoom.

## Limits and handover

This loopback application supports local demonstration. Study deployment requires authenticated access, consent, retention controls and independent validation. Webcam observations describe sampled movement and frame quality. The round grouping uses game onset and end markers in the browser clock domain and the camera callback time. Display latency, camera hardware latency and external device synchronization remain unmeasured. Synthetic EEG and Astro Rescue measurements are outside the retrospective BALLADEER model domain. The portal exposes no probability, diagnosis or clinical category. Fusion results remain in the [retrospective experiment report](../experiments/BALLADEER_BEHAVIOURAL_AND_FUSION.md).

Scored webcam summaries exclude practice, transitions and breaks. Tracking coverage uses scored usable poses divided by sampled frames. Signed angles use the calibrated neutral reference, and report the mean, observed range and latest valid pose for the session. The round cards show the signed means. Near-neutral time uses a 20° rotation-distance threshold. For successive valid samples no more than 500 ms apart, the elapsed interval is attributed to the endpoints' near/away states, split equally when the states differ. Movement frequency counts adjacent rotation changes of at least 5° per minute of observed pair time. The report excludes gaps and out-of-round samples from those durations and leaves unsupported measurements unavailable. These are technical descriptions of head pose, with no inference about gaze, attention or ADHD.

The family report compares the first three and last three completed rounds when at least six rounds are available. Each comparison group contains 18 matching aliens. It shows changes in matching and non-matching picks separately and does not infer why the counts changed. Its round table uses the saved game results and calibrated webcam observations, keyed by round ID. Previous saved reports remain readable and display only the measurements they recorded. The report distinguishes simulated EEG, research archive playback and sessions without EEG. The same **What you can do next** guidance appears for every session in both the report and its PDF.

Head angles use the neutral-relative rotation from the camera’s original frame. The code decodes the detector’s column-major transform before decomposing its rotation. [MediaPipe matrix serialization](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/framework/formats/matrix.cc)
