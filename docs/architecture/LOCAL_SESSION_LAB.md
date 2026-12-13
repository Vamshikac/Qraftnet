# Local multimodal session lab

## Repository audit and integration choices

The QRAFT-Net checkout tracks Vamshikac/Qraftnet, with integration changes on
`ml-development`. Its historical research pipelines, original EEG loader and
archived behavioural and matched-model results remain in place. Astro Rescue
was imported unchanged from Qraftnet's `origin/feature/attention-game`
commit `be8f452`, including its event schema, feature mapping and browser
fixtures. The integration adapter wraps the served event logger and scorer
only for the embedded task. The original static task and its exports retain
their original behaviour.

The sibling NeuroFocus checkout tracks Vamshikac/NeuroFocus. Its dirty main
worktree, `origin/balladeer-handoff`, duplicate procedural webcam examples,
standalone EEG training, digital twin demonstrations and temporal scripts are
preserved. Webcam demos open the device and their own GUI at import or launch,
and the simulation demos use separate clocks and independent data conventions.
The integrated webcam worker uses the existing local MediaPipe model asset and
Python environment through a subprocess. Qraftnet preserves its separate
pinned ML environment. The integrated twin implements the three demonstrated
hardware stages using its own synthetic input and shared acquisition boundary.
No older research results, private samples or fitted artifacts were migrated.
The nearby NEUROFOCUS_EEG folder is a separate local prototype and data folder,
with no Git checkout detected. It is outside this integration.

## Launch and operation

On this computer, open `Launch-QRAFTNet.cmd` to start the local application.
The launcher uses Qraftnet's pinned `.venv`, starts the HTTP service on
`127.0.0.1:8765`, and opens the browser. It uses the sibling NeuroFocus
`.venv_twin` and MediaPipe Face Landmarker asset when both are present.
Alternate supported runtime and model paths can be passed to the Python
launcher. The game and twin work when the camera runtime or device is missing.
The web interface starts the webcam only after the explicit Enable webcam
action in an active session. The user can disable it at any time. The worker
stops on finish, when the dashboard disconnects, and on the session time limit.

The dashboard exposes webcam pose and sustained head-turn observations, blink
events, game counts, a labelled Fp1 synthetic waveform, spectral summaries,
signal quality trends and a user-initiated final JSON report. The service keeps
a single active session in memory. It does not save camera frames or send them
to the browser. The report stores window-level observations, the final task
score when present and a labelled synthetic trace. It includes no participant
identifier and is meant to remain local. Closing the launcher ends the service.

## Time and quality

Browser game events use the existing monotonic event origin. The bridge adds
the browser's monotonic time origin and maps frame event times to the server
clock using five startup round trips. It uses the least-delay midpoint and
rejects an uncertainty bound above 100 ms. This is a software timestamp
estimate, with no display-onset photodiode, physical camera exposure timestamp
or device drift measurement. The MediaPipe worker stamps received frames using
the same Windows monotonic performance-counter epoch as the server. Camera
timestamps represent frame receipt and the computational delay is separate.

The analysis uses complete, nonoverlapping eight-second windows starting at the
first scored game block. Event counts include logged toggle actions. Incomplete
tail windows remain outside the temporal table. The webcam starts with a
20-frame neutral-pose baseline. Experimental thresholds classify sustained
head turns after 1.5 seconds of yaw or pitch deviation. Blink events use
bilateral blink blendshapes and the duration of an observed closure followed by
an opening. A missing face breaks blink and head-turn runs. These are coarse
observations and depend on viewpoint, lighting, cadence and calibration. Head
direction is a proxy and does not measure gaze. There is no webcam-based
diagnosis or attention prediction.

Webcam coverage is time supported by valid observations, with no extrapolation
past 250 ms. A window needs at least 70% tracking coverage before it reports a
forward-facing fraction or links gameplay actions to pose. Linked actions use
the latest valid pose observation only when its age plus the browser clock
uncertainty is within 250 ms. Sparse or absent webcam data stays unavailable.
The virtual signal has its own quality axis and never contributes to a human
attention estimate. The multimodal output is an aligned, quality-gated
description of the available sources.

## Virtual acquisition

The twin creates a deterministic four-channel synthetic spectral mix and
contact noise, applies virtual BioAmp gain and clipping, and converts to and
from a 10-bit Arduino-like ADC. The fault mode cycles through nominal input,
packet loss, amplifier clipping and electrode dropout. Received samples use
session-relative timestamps at 128 Hz with sequence discontinuities where
packets are missing. The software exposes only the time-elapsed prefix for the
live trace. Each final window uses the existing EEG offline filter and Welch
extraction with a simulation-specific window overlap. The usable sample
fraction is normalized by expected samples, so lost packets reduce coverage.
Boundary guards can lower nominal coverage. The trace and spectral summaries
are tagged `synthetic_digital_twin` throughout. The app has no physical EEG
input and does not treat this signal as a recording, a person's EEG or an
Emotiv-compatible feature vector. The offline BALLADEER research scripts
remain available for compatible original recordings and exports.

## ML compatibility and validation

Published historical Attention Robots speed, omission and commission fields
differ from Astro Rescue's scoring rules and denominators. The live task
therefore reports game observations and explicitly withholds historical
behavioural ML inference. The offline standalone research CLI enforces the
original export schema. The matched EEG-gameplay results remain unchanged:
the tested fusion methods did not improve balanced accuracy or ROC-AUC
relative to gameplay alone. The app does not present a combined attention
score. A learned common endpoint requires prospective validation, compatible
measurements, and independent synchronized data.

A new [aggregate age sensitivity](../experiments/ROBOTS_AGE_SENSITIVITY.json)
uses the same 58-person cohort and five held-out folds. Mean age was 15.10 years
for released no and 11.52 years for released yes. Removing linear age-related
feature variation using training-fold-only regressions reduced held-out
ROC-AUC from 0.770 to 0.556 for behaviour, 0.621 to 0.517 for EEG and 0.694 to
0.522 for early fusion. Age-only ROC-AUC in the previous matched results was
0.792. These differences show that age and age-related feature variation are
important to interpreting this cohort. Residualization can also remove
information shared with other processes. It does not establish a causal age
effect, age fairness, or transfer to Indian children.

## Verification and remaining work

- The Python suite covers existing historical pipelines plus the session
  clock, camera observation logic, simulated faults and quality-aware
  withholding. Run it with the Qraftnet environment and `src` on `PYTHONPATH`.
- The Edge end-to-end fixture starts a disposable loopback server and browser.
  It exercised both interruption and a full 45-second completion, verified
  the integrated game and clock, the no-camera fallback, original game score,
  virtual packet loss, trend rendering, withheld inference and local report
  download. It also verified that an unrelated web origin cannot start a
  session. No real webcam frames were used for these checks.
- The MediaPipe model initialized successfully in the NeuroFocus camera
  environment. Physical-webcam accuracy and latency, browser/device clock
  drift, visibility robustness, and pose/blink agreement with an independent
  reference still need an opt-in hardware session. The browser fixture does
  not test these attributes.
- The dashboard uses synthetic EEG. The standalone [virtual EEG adapter](VIRTUAL_EEG.md)
  supports recorded replay with independent provenance. Joining future
  measurements requires verified device timing and a common endpoint.
  Persistent collection, institutional consent and a database are outside
  the local in-memory demo.
