# QRAFT-Net system architecture

QRAFT-Net proposes a research screening-support prototype for temporal attention in Indian children. The initial deployment is an operator-supervised research workstation with offline session analysis and an authenticated report portal. Reports describe task performance, data coverage, and uncertainty. Clinical diagnosis and automated eligibility or treatment decisions are outside scope.

## Component boundaries

~~~mermaid
flowchart LR
    C["Consent and assent verification"] --> S["Session coordinator"]
    S --> E["EEG device adapter"]
    S --> G["Original task client"]
    S --> W["Optional local camera processing"]
    E --> T["Capture and synchronization"]
    G --> T
    W --> T
    T --> Q["Window eligibility and modality features"]
    Q --> F["Calibrated fusion or abstention"]
    F --> R["Researcher review and report"]
    T --> V["Restricted research storage"]
    Q --> V
    R --> P["Authenticated portal"]
    B["BALLADEER offline adapter"] --> Q
~~~

The [data flow](DATA_FLOW.md) defines timestamps, consent checks, storage, and processing boundaries. The [fusion design](FUSION_DESIGN.md) specifies what can be combined and when to abstain. The [validation strategy](VALIDATION_STRATEGY.md) defines the evidence required before reports are shared.

| Component | Evidence and design decision |
| --- | --- |
| EEG import, QC and spectral features | **BALLADEER-supported.** Prototype separately for CGX Slackline and Emotiv Robots/CogniFit. Deployment montage, reference and artifact tolerances require independent validation. |
| Behavioral summaries | **BALLADEER-supported within each task's fields.** Slackline supplies recorded target responses and omissions. Robots supplies block summaries and partial hit coverage. The original game requires its own timing, scoring and psychometric validation. |
| EEG plus gameplay | **BALLADEER-supported at session scope.** 546 baseline same-session pairs across 153 participants. Lag and drift are unverified. Temporal fusion requires future paired recordings with measured clock alignment. |
| Camera observations | **Independent validation and future pairing.** Tobii object listings can motivate a separate comparison. They provide neither webcam frames nor equivalent metrics. Camera accuracy and coverage require evaluation against synchronized reference observations. |
| Three-modality fusion and Indian population claims | **Future paired recordings.** Use the intended EEG device, original game and optional webcam within the same sessions, with independent endpoints and a local external evaluation. |
| Portal, access, and report review | **Independent validation.** Verify consent enforcement, authorization, usability and traceability with synthetic records before introducing participant data. |

[Phase 2 research](../research/BALLADEER_RESEARCH.md) · [Feature mapping](../research/DATASET_FEATURE_MAPPING.md) · [Scientific limitations](../research/DATASET_LIMITATIONS.md)

## EEG acquisition and features

- Require a documented scalp montage, reference/ground, native rate, signal units, gain/resolution, dynamic range, analog filters, contact/impedance indicators where available, packet counters, device and host timestamps, firmware, and an event marker interface. Bench-test buffering, reconnects, dropout, timing jitter and drift before connecting participants. Device selection, electrical safety review, and any purchase are open decisions. Use an institution-approved acquisition setup.
- Preserve native samples and channel identity. Apply ingestion checks before filtering. Segment at clock resets, discontinuities and dropouts. Record raw and processed QC, including coverage, flatline, clipping, jumps, sustained drift, line interference, contact and motion proxies. Track usable channels and interpolation separately. Use per-device thresholds with labeled technical validation. The Phase 2 whole-file sensitivity screen informs review but is unsuitable as a blanket window rejection policy.
- Evaluate a 0.5–40 Hz offline candidate only where hardware and feature definitions permit. Validate filter edges, phase, mains handling and anti-aliasing before resampling. Keep prospective replay causal or explicitly account for filter delay. Choose rereferencing per montage and compare its effect. Version candidate 4–8 s windows and any overlap. Exclude intervals crossing invalid gaps and preserve channel masks. [MNE filtering and resampling](https://mne.tools/stable/auto_tutorials/preprocessing/30_filtering_resampling.html)
- Start with robust amplitude summaries and Welch absolute and relative band power with recorded parameters and denominator. Treat ratios as exploratory and mark undefined values. Fit regularized linear models first within device/task strata. Single-channel features may be possible where a real common electrode site exists. Compare electrode locations and reference before transferring any feature definition across devices. Connectivity and event-related features require suitable channels and independently verified timing.

## Original task and webcam observations

Use an original target-detection task with simple illustrated objects, practice and a comprehension check. A separate timed visual search may test scanning and speed–accuracy trade-offs. Freeze target prevalence, trial timing, distractor rules, response window, feedback and scoring before evaluation. Separate interruption, observed withholding and missing telemetry. For verified exposures, calculate hits and omissions per valid target, false alarms per valid nontarget, and median and interquartile range of valid first-hit reaction times. Log corrections and compute original search progress using an explicit processed-item rule. Treat cross-task agreement as an empirical question because historical Robots scoring cannot be reconstructed exactly.

Camera use is optional and explicitly consented. Process on the capture workstation and store derived observations only by default. Candidate observations include usable-frame fraction, coarse screen-facing or head-orientation fraction among usable frames, and changes in head pose. Use known lighting, distance and occlusion checks. Treat absence of a usable frame as missing. Head orientation measures observable movement and posture. Any inference about attention requires a validated relationship with the study target. Evaluate agreement and missingness with a separately defined synchronized reference. Exclude facial identity, emotion labels, and continuous video retention from the initial prototype.

## Portal, database and report

Use a local-first research workstation and an authenticated study portal. Proposed boundaries are a Python API with study-scoped authorization, a relational database for metadata and immutable report versions, and separate encrypted storage for consented raw EEG and task events. Keep identity linkage and consent documents in a restricted institutional store. Provide operator session verification, researcher QC review, and controlled export. Use a versioned report with protocol, timestamps relative to session, usable windows and trials, missing modality reasons, validated estimates and intervals if applicable, and abstention explanations. Only authorized staff may release a report. Use a summary-only report before predictive validation. [Data flow and storage](DATA_FLOW.md)

## Planned virtual EEG hardware

The roadmap includes a Virtual EEG Hardware Simulation phase before Physical EEG Hardware Integration. A common adapter interface exposes stream metadata, time and sample indices, connection state, and controlled start and stop. An adapter will provide real-time paced replay of recorded BALLADEER data or seeded synthetic waveforms, with configurable sampling, dropouts, clock gaps, disconnected or flat channels, noise, amplitude artifacts and device failures. The capture coordinator will route it through the actual quality assessment, preprocessing, feature extraction and inference interfaces. Source provenance distinguishes replay, synthetic and physical recordings. Virtual testing supplies software integration evidence. Physical bench and clinical validation remain separate compulsory steps. [Implementation plan](../../IMPLEMENTATION_PLAN.md)
