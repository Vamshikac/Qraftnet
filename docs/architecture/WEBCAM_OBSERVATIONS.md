# Phase 6 local webcam observations

The standalone browser module provides optional camera preview and derived technical observations. It has no classifier for attention, clinical status, identity or emotion. It neither alters Astro Rescue nor connects to Suha's branch.

## Launch

From the repository root, install the pinned MediaPipe runtime and Face Landmarker model once. The installer checks SHA-256 and keeps the runtime assets out of Git. Then serve the webcam app on loopback.

```powershell
& .\.venv\Scripts\python.exe -B scripts/setup_webcam_assets.py
& .\.venv\Scripts\python.exe -B -m http.server 8770 --bind 127.0.0.1 --directory apps/webcam
```

Open [the webcam demo](http://127.0.0.1:8770/) in Edge. Select **Enable camera** and grant browser permission. Choose **Set neutral reference** while one well-framed person faces the screen and holds still. **Stop camera** releases tracks and clears the preview. The tab also releases the camera when hidden or closed. **Download summary** saves derived counts and metrics for that recording only. The first install requires network access. The app uses locally served assets during camera capture. [Browser camera permissions](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) · [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker?tab=Web)

## Measurements

**Mirror camera** is enabled by default. It flips the displayed video and its landmark dots together. The detector and measurements continue to use the original video coordinates and timestamps.

Sampling uses at most five distinct displayed video frames per second. The browser reports evaluated-frame coverage, which differs from the device's native frame rate or continuous recording coverage. A 64×48 temporary canvas supports brightness checks. MediaPipe processes the preview in video mode with facial expression output disabled. The app holds only the current preview and a small number of recent orientation matrices in memory. It writes no raw video, still images or landmarks and records no audio.

| Measurement | Definition |
| --- | --- |
| `sampled_frames` | Distinct video frames evaluated by the browser. |
| `usable_pose_fraction` | Usable head poses divided by sampled frames. The short-resolution threshold is 320×240. Mean downsampled luminance must be 35–220 on a 0–255 scale with standard deviation at least 12. |
| Exclusion counts | Each rejected frame has one reason. The module requires one detected face, a face span of 18–80% of frame width, a 2% boundary margin and a usable transform. Lighting, framing and model confidence can influence results. |
| `mean_adjacent_head_step` | Mean relative rotation in degrees between successive usable sampled poses with at most 500 ms separation. A rejected sample breaks adjacency. This describes sampled rotation, including roll. |
| `near_reference_fraction` | Fraction of compared poses no more than 20° from the operator-set neutral reference. Reference capture requires eight consecutive usable samples within 10° of the first in five seconds. The denominator resets when a new reference is accepted. |

The transform's rotation block is normalized for scale. Relative angle uses the trace relationship between the two rotation matrices. Attempted references without usable frames are marked unavailable. Metrics needing missing poses or an unset reference are omitted. Fractions describe the sampled video and should be interpreted with their counts. These are prototype thresholds. Lighting and cropping checks are technical proxies, and explicit occlusion detection, head-pose accuracy, physical timing and suitability for child participants still require independent validation. The observations do not measure gaze, and their values are not equivalent to Tobii observations. [MediaPipe transform and landmarks](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker?tab=Web) · [Browser video sampling](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback)

## Optional application handoff

The demo exposes `window.qraftnetWebcam`. A future same-origin host can bind the camera module to the approved game's anonymous UUID after an operator enables capture. `beginSession(id)` clears earlier measurements when switching IDs. `summaryFor(id)` rejects a foreign ID and returns only the existing `qraftnet-webcam-summary-v1` payload. A session with zero sampled frames exports an empty metric list. Stop capture when the operator ends the session or the page is left.

```javascript
const webcam = webcamFrame.contentWindow.qraftnetWebcam;
const demo = demoFrame.contentWindow.qraftnetDemo;
const sessionId = demo.activeSessionId();
webcam.beginSession(sessionId);
// Call while the game and camera session are still active.
demo.submitWebcamSummary(webcam.summaryFor(sessionId));
```

This contract is a local adapter boundary. Deployment, automatic camera/game start-stop coordination, cross-stream clock alignment and database persistence remain separate. Study use requires the project's approved consent and assent procedures.

## Verification

The browser tests can be served from the repository root during development:

```powershell
& .\.venv\Scripts\python.exe -B -m http.server 8756 --bind 127.0.0.1
```

Open [the webcam tests](http://127.0.0.1:8756/tests/webcam_browser.html). The core tests use constructed data and camera permission doubles. For the optional real-model integration test, install the vendor assets and fetch Google's public MediaPipe software fixture `portrait.jpg` into ignored `tmp/webcam-vendor-portrait.jpg`, then open [the vendor-fixture test](http://127.0.0.1:8756/tests/webcam_browser.html?vendor). The fixture is displayed through a browser-generated stream and does not open a physical camera. [Vendor test image](https://storage.googleapis.com/mediapipe-assets/portrait.jpg)

All four webcam browser checks and 79 Python regressions passed. A separate Edge check opened the native camera API with a browser fake device, sampled frames, verified no audio tracks or external resource requests, and confirmed track release and mobile layout.
