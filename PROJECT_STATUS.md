
# QRAFT-Net — Project Status

Last updated: 14 December 2026

## 1. Project Objective
Develop a multimodal screening support system for
children with attention-related difficulties using EEG,
gameplay behaviour and webcam observations.

The system is not a clinical diagnostic tool.

## 2. Current Phase
Phase 5 is complete and Astro Rescue's approved design and mechanics are frozen. Phase 8.2 archived BALLADEER replay and Phase 6 webcam observations are published on `feature/model-integration`. Phase 10 adds a local review portal, SQLite storage and descriptive reporting on the same branch for review before merge.

## 3. Development Progress
- [x] Project setup
- [ ] Literature survey
- [x] Dataset research and validation
- [x] System architecture and technical design
- [x] EEG data loading and validation (Phase 4.1)
- [x] EEG preprocessing and window quality (Phase 4.2)
- [x] EEG feature extraction and validation (Phase 4.3)
- [x] EEG baseline model training (Phase 4.4)
- [x] Detailed EEG model evaluation (Phase 4.5)
- [x] Research model persistence and inference (Phase 4.6)
- [x] Astro Rescue design, alignment and playable prototype (Phase 5.1)
- [x] Astro Rescue four-planet gameplay and timing checks (Phase 5.2)
- [x] Astro Rescue mission-specific rules and balanced alien variants (Phase 5.3)
- [x] Astro Rescue immersion, animations and voice assistance (Phase 5.3.1)
- [x] Astro Rescue behavioural feature extraction (Phase 5.4)
- [x] BALLADEER–Astro Rescue behavioural compatibility audit (Phase 5.5)
- [x] Attention assessment game and integration handover (Phase 5.6)
- [x] Retrospective BALLADEER behavioural baselines (Phase 7.1)
- [x] Retrospective BALLADEER quality-guided fusion evaluation (Phase 7.2)
- [x] Standalone opt-in webcam observation demo (Phase 6)
- [x] Webcam integration with the local review portal
- [ ] Independent webcam validation
- [ ] QRAFT-Net fusion
- [x] Virtual EEG Hardware Simulation · seeded synthetic acquisition and monitor
- [x] Virtual EEG Hardware Simulation · paced BALLADEER replay for Robots EPOC X 128 Hz (Phase 8.2)
- [ ] Physical EEG Hardware Integration
- [x] Local demo website and SQLite database (Phase 10)
- [x] Descriptive demo reports with browser printing (Phase 10)
- [x] End-to-end local portal verification
- [ ] Final testing

## 4. Completed Work
- Verified the existing Git repository on main with origin configured for Vamshikac/Qraftnet.
- Created the local .venv with Python 3.12.10.
- Added .gitignore and a README that describes the objective, proposed modalities, scope, and development status.

### Setup verification

- The default python command reported Python 3.15.0. The Python launcher selected Python 3.12.10 for .venv.
- The virtual environment's interpreter reported Python 3.12.10, resolved its prefix to .venv, and had a distinct base prefix. Imports of pathlib, ssl, and sqlite3 succeeded.
- Git ignore checks passed for 15 paths expected to be ignored and five paths expected to remain visible.
- Git status on main showed the local setup files as unstaged changes. Git excluded .venv from the normal status output.

### Phase 4.1 EEG loader and verification

- Added reusable EEG contracts and a read-only BALLADEER adapter. The adapter streams native EEG samples, retains the condition, participant and session association internally, and separates recruitment from released assessment status, including undetermined labels.
- Supports CGX Quick-32r at 500 Hz with 29 scalp channels and Emotiv EPOC X/Plus at 128 or 256 Hz with 14 scalp channels. Preserves native clocks and auxiliary column metadata. The loader accepts multi-stream Emotiv rate metadata and the verified alternate CogniFit filename convention.
- Added an aggregate-only validation CLI. It reports coded inventory exclusions and header or sample issues. It checks dimensions, declared Emotiv sample count and endpoints, finite samples, primary timestamp order, and device-specific packet counters. Timestamp gaps, counter discontinuities and effective rate deviations are flagged separately from fatal errors.
- Python 3.12.10 with the standard library was sufficient. No third-party dependencies were installed. All 14 synthetic tests passed, including the CLI identifier-redaction test.
- Read-only BALLADEER integration recognized all 683 recording headers across nine condition/device/rate strata, with 107 missing EEG opportunities reported. One recording per stratum passed full streaming validation, covering 1,947,059 rows. One 256 Hz CogniFit recording produced one timestamp-gap warning and one counter-discontinuity warning. This Phase 4.1 integration checked representative samples, while the separate Phase 2 audit scanned the full corpus.

Run the synthetic suite from the repository root:

~~~powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
~~~

Set BALLADEER_DATASET_DIR to the extracted directory outside the repository. Validate all headers and one recording per stratum using:

~~~powershell
& .\.venv\Scripts\python.exe -B scripts/validate_balladeer_eeg.py --representative
~~~

Omit --representative to stream all recognized recordings. The Phase 4.1 CLI reports aggregate counts. Reference identity and inter-stream alignment remain unverified.

### Phase 4.2 EEG preprocessing and verification

- Added device-aware offline SOS filtering and native-rate window segmentation with independent raw channel flags and guards for discontinuities and filter edges. Windows can remain usable when isolated channels fail the screen. The CLI emits aggregate coverage and exclusion reasons.
- Python 3.12.10, NumPy 2.2.6 and SciPy 1.15.3. Pip 25.0.1 was bootstrapped for installation. Dependency consistency check passed. See [thresholds, rationale and usage](docs/architecture/EEG_PREPROCESSING.md).
- All 24 synthetic tests passed, including frequency response, no cross-gap filtering, CGX burst timing, missing samples, localized rejection and overlap accounting.
- Representative read-only assessment covered all nine device, rate and condition combinations and 1,947,059 rows. It returned 4,440 usable and 322 rejected windows out of 4,762. All nine recordings had usable windows. Their usable-window union covered 1,859,416 observed samples (95.50%).

- Full-corpus assessment completed across all 683 recordings and 108,768,505 observed sample rows, with zero recording errors. 208,520 windows were usable and 22,618 rejected. 677 recordings had usable windows covering 88.72% of observed sample rows after deduplicating overlap. See the preprocessing document for per-stratum coverage and reason counts.

### Phase 4.3 EEG feature extraction

- Added 17 per-channel features from quality-screened native-rate windows, including Welch absolute and relative powers, exploratory theta/beta ratio, robust time-domain measures, Hjorth parameters, and spectral entropy. Recording summaries are per-cell medians requiring at least three valid windows. Retain quality, grouping keys and support in optional private exports.
- Reused Python 3.12.10, NumPy 2.2.6 and SciPy 1.15.3. Dependency consistency passed. All 30 synthetic tests passed, including known band powers at 128/256/500 Hz, feature edge cases, grouping, and private export behavior.
- Representative aggregate-only extraction produced 4,440 window rows and nine recording rows from nine recordings across all nine condition, device and rate strata (five unique participants).
- See the [feature definitions, run commands and references](docs/architecture/EEG_FEATURE_EXTRACTION.md). The pipeline preserves each device-specific channel set and uses participant keys for grouping and aggregate counts.

- Full-corpus aggregate-only extraction processed 683 recordings from 156 unique participants with zero file errors. It produced 208,520 window rows (61,534,135 valid and 1,354,135 missing cells) and 677 recording summaries (264,503 valid and 2,193 missing cells). Six recordings had no usable windows. The feature documentation records dimensions and counts separately by condition, device and rate.

### Phase 4.4 retrospective EEG baseline

- The target is definite released BALLADEER assessment status, yes versus no. Undetermined status is excluded. Recruitment group remains a separate cohort descriptor.
- Implemented fixed majority, logistic, RBF SVM and random forest baselines with an age-only comparator. Use identical participant-stratified folds within each device, rate and condition stratum. Imputation and scaling are fitted inside training folds.
- Added recording-only private export and aggregate-only cohort and model commands. Pinned scikit-learn 1.6.1, joblib 1.4.2 and threadpoolctl 3.6.0 in the Python 3.12.10 environment. Reused NumPy 2.2.6 and SciPy 1.15.3.
- All 38 synthetic tests and the dependency consistency check passed. See the [baseline protocol and commands](docs/experiments/EEG_BASELINE_RESULTS.md).

- Private export generated 677 recording summaries. The pretraining audit found 136 unique participants with definite assessments (86 yes, 50 no), excluded 20 undetermined participants across 80 summaries, and found 2,057 missing feature cells. Seven strata supported five folds and 591 held-out recording predictions per model. Each 256 Hz stratum had only one negative participant and was skipped.
- Retrospective results varied across cohorts. The Robots EPOC X forest reached 0.817 mean balanced accuracy and 0.805 mean AUROC, compared with 0.803 AUROC for age alone. Both EPOC Plus 128 Hz forests predicted every held-out record positive at the fixed threshold. See the baseline report for all folds and confusion matrices.

### Phase 4.5 detailed EEG evaluation

- Reused the private summaries and the seven evaluable cohorts. Compared age-only, EEG-only and combined models on the same participant folds. Fixed sensitivity tests included age and quality strata, feature-family ablations and class weighting. SVM sigmoid calibration used nested training-fold predictions.
- In Robots EPOC X, combined forest minus age AUROC was +0.011 (95% conditional interval ?0.107 to +0.129). The combined logistic model had worse Brier error than age alone. Class-weighted EPOC Plus forests still predicted every held-out participant positive.
- All 42 tests passed. Real-data evaluation completed and produced aggregate score tables and calibration plots. No fitted models were persisted. [Detailed evaluation](docs/experiments/EEG_MODEL_EVALUATION.md)
- Added a planned Virtual EEG Hardware Simulation phase before Physical EEG Hardware Integration. The roadmap covers shared acquisition, replay, synthetic streams, timestamps, configurable rates, fault injection and end-to-end integration checks.

### Phase 4.6 research model persistence and inference

- Refit and saved the Robots EPOC X 128 Hz EEG forest, age-only logistic comparator and constant prevalence comparator in a private local bundle outside Git. The fixed refit used 238 columns from 62 participants (31 definite yes, 31 definite no). Eleven undetermined summaries were excluded.
- Added a versioned recording-level inference boundary. Checks cover source, condition, device, rate, channel and feature order, preprocessing settings, usable sample coverage, finite values and feature support. The current gate requires 90% observed-sample coverage and three valid contributing windows per feature cell.
- Signal quality, uncalibrated probability and unavailable individual uncertainty are represented independently. The EEG branch withholds for incompatible or insufficient inputs. Lossless BALLADEER replay can reuse the contract once its acquisition adapter is built.
- Five read-only BALLADEER integration recordings reproduced the private archived feature rows exactly. All five passed the inference gate and produced identical results before and after saving. This exercise used refit records and measures software behavior.
- All 48 tests passed, including six new inference tests for serialization, compatibility, malformed inputs and withheld predictions. The dependency check passed in the existing Python 3.12 environment. See the [inference documentation](docs/architecture/EEG_INFERENCE.md) for versions, run commands and artifact trust requirements.

### Phase 5.1 Astro Rescue

- Reran the read-only BALLADEER behavioral audit and confirmed 150 valid Robots summaries, four score slots for speed and errors, 14 entries in each `maxBots` array, 83 files with hit fields and 148 with fractional speed values. The source describes 14 timed rows of 20 seconds each. The mapping of rows to exported blocks, per-session target distribution, exact scoring and item response timing remain unverified.
- Built a browser-native space adventure with original assets, interactive tutorial, independent practice and one seeded 45-second assessment. Separated rendering, protocol configuration, monotonic events and replayable scoring. Synthetic demonstration data stay in memory or a user-requested local download.
- The results and export use `interaction_rate` for distinct cells toggled per minute in completed blocks. Incomplete blocks leave the metric undefined. Rechecked all 2,100 `maxBots` entries against the bundled description and audit formulas. The field spans 0–47, with no verified mapping to exported working speed or the meaning of zero.
- All 48 existing Python tests and 11 synthetic browser checks passed. Edge checks covered the playable flow, simulated timeout, interruption and export replay. The menu was visually checked in desktop Edge. No participant testing occurred.
- See the [design and launch instructions](docs/architecture/GAME_DESIGN.md), [feature mapping](docs/architecture/GAME_FEATURE_MAPPING.md), and [event schema](docs/architecture/GAME_EVENT_SCHEMA.md).

### Phase 5.2 Astro Rescue gameplay

- Preserved the landing art and alien style. Added the four-planet route, three 20-second rounds per planet, briefings with optional narration, reduced-motion-aware transitions, optional breaks and a final descriptive summary. Configurable scored duration is 240 seconds by default.
- Balanced the same target and distractor characteristics across every scored round. Each grid has one or two targets per row and quadrant. Every position is used for a target two to five times across the twelve saved forms. These are synthetic balance properties.
- Added raw timing markers and replayable round, planet and session totals. Partial rounds stay out of aggregate score calculations. Interaction rate remains separate from historical BALLADEER working speed, and the `maxBots` mapping is unresolved.
- All 48 existing Python tests and 15 standard browser checks passed. An additional Edge timing check passed using three real-clock rounds and synthetic clicks. Timeout handling was 3.1–9.2 ms after the logical deadline. Physical display and input latency were outside the measurement. See the [browser results](docs/architecture/GAME_DESIGN.md#browser-checks).

### Phase 5.3 Astro Rescue varied missions

- Versioned the four mission rules and added unscored comprehension checks before new rules. The fixed-rule comparison remains available. Round events retain the active rule ID and replay rejects incompatible rule IDs.
- Added six original body shapes and three colours. Every scored board keeps six targets, and every included shape-colour pair contains one target and three distractors. The twelve layouts are deterministic and retain the per-row and per-quadrant target constraints.
- All 48 Python tests and 17 browser checks passed. The approved landing page and orbit artwork were preserved, and EEG modules were untouched. Difficulty equivalence and BALLADEER compatibility remain unvalidated.

### Phase 5.3.1 Astro Rescue immersion

- Added NOVA, subtitle-backed browser voice, opt-in synthesized music and chimes, mute, replay, scene skip and reduced motion. The approved artwork and scored creature designs remain in use.
- Flight, arrival, rescue and celebration use progression alone. The scored view suppresses NOVA, voice, music and cinematic motion before grid onset. Transitions use a separate presentation event stream on the gameplay clock. Breaks retain the existing pause/resume events.
- All 48 Python tests, 20 standard Edge checks and the optional real-clock timing check passed. Each sampled round retained 20,000 ms of logical scored time. Edge observed deadlines 1.6–6.7 ms late. The EEG modules, protocol generator and scoring module were untouched during Phase 5.3.1.

#### Review corrections

- Reworked alignment with a full-width NOVA panel, grouped toolbar, clearer planet cards and mission results. Checked the three requested desktop sizes, tablet and portrait/landscape mobile layouts. Captured review screenshots under the ignored `tmp/astro-rescue-review` directory.
- Confirmed the old voice selector chose an online provider and lacked a no-start watchdog and queue-drain handling. The exact round-two failure did not recur in the earlier native baseline. The updated controller prefers installed English voices, keeps one live utterance, waits for cancellation, and retries bounded provider failures without retaining stale narration.
- All 48 Python tests and 21 standard Edge checks passed. The full native, real-clock twelve-round run reached the final debrief with replay and all 240 seconds of scored time. A separate process-scoped Windows audio meter detected NOVA's speech output. No EEG, scoring, seeded layouts, or event schema changes were made in this correction.
- The user manually checked the corrected interface and approved the game release on the feature branch.

### Phase 5.4 Astro Rescue behavioural features

- Published the approved game as commit `836380fc6e157af0108fce007941615a7ff78b57` on `origin/feature/attention-game`. Before implementation, the checkout was clean and matched the remote branch. The release passed all 48 Python tests, 21 standard browser checks, and both optional browser runs for native narration and real-clock timing.
- Built a local file-in/JSON-out extractor based on the existing game scorer. The extractor supports fixed-rule and varied-mission demo logs and recomputes round, mission and session features from raw events. It flags missing coverage instead of assigning scores to unstarted or interrupted rounds.
- All 25 standard browser checks passed after implementation. The twelve-round synthetic browser export yielded 240,000 ms of scored time, 12 hits, 60 omissions, 12 commissions and 6 distinct toggled items/min. A hand-counted interrupted-session fixture separated observed partial activity from completed-round outcomes. No participant or model evaluation was performed.
- Added an independent Python replay, feature library and command-line entry point. See [behavioural feature definitions and launch instructions](docs/architecture/GAME_BEHAVIOUR_FEATURES.md).
- Before saving Phase 5.4, all 52 Python tests and 25 standard browser checks passed. The Python extractor agreed with the browser on five synthetic exports, including a full varied session, partial varied and fixed sessions, a completed zero-response round, and a log with no recorded rounds. The approved game and EEG modules were unchanged.
- Pushed Phase 5.4 as `6de3abc95754ff367d59cff7f5fb41f37431f81c` and verified a clean, synchronized feature branch before starting Phase 5.5. Both optional browser checks also passed.

### Phase 5.5 compatibility audit

- Read all 150 valid Attention Robots summaries in place. All contained four speed and error fields and a 14-position `maxBots` array. Eighty-three had the four hit fields. No identifiers or per-record values were exported.
- Means of `maxBots` positions 2–4, 5–7, 8–10 and 11–13 reproduced all 600 speed values. The maximum residual was 0.00000333. The older exhaustive split covering all 14 positions remains a distinct negative check. Position semantics, why the edge positions are omitted, and error block grouping remain unresolved.
- Documented the compatibility matrix and prospective validation requirements in the [Phase 5.5 report](docs/research/BALLADEER_ASTRO_RESCUE_COMPATIBILITY.md). No cross-game behavioural feature has verified numerical equivalence. For historical-only research, the shared fields support 131 definite labels, with hits available for a distinct 73-person definite subset. The reproducible audit and positive and negative synthetic triplet checks passed.
- Pushed Phase 5.5 as `93923452a694eea2751fcb6bb2ee54a168659ef4` and verified a clean synchronized checkout before starting Phase 5.6. The read-only audit recheck, 52 Python tests and 25 browser checks plus both optional checks passed.

### Phase 5.6 final Astro Rescue verification

- Verified both complete twelve-round game modes, training, progression, timed playback, summaries and JSON replay. Added an optional versioned capture envelope with a fresh playthrough ID, browser-clock anchor markers and scoped stimulus IDs. Gameplay, scoring, artwork and EEG modules were preserved.
- All 52 Python tests and 26 standard browser checks passed. The Python extractor agreed with the browser on eight cases, including complete fixed and varied exports and interrupted and incomplete evidence. Replays reject mismatched IDs and clock anchors. The unaccelerated timing check retained 20,000 ms of logical scored time in each sampled round.
- Added the [integration handover](docs/architecture/ASTRO_RESCUE_HANDOVER.md). The browser-side timestamps support structured future capture. External clock alignment, consented device recording, cross-game use and clinical validity remain outside this phase.
- The remaining unaccelerated Edge narration check passed on retry with one initial activation. All twelve rounds, the break, the final narration and replay completed. The first attempt stalled at Ember round 1 after the first voice reported an interruption and the fallback emitted no word-boundary callback before timeout. Native speech reliability can vary by browser or voice provider. The approved narration code was unchanged.

#### Phase 5.6 presentation review

- Replaced the full-width NOVA panel with a compact bottom-right subtitle and keyboard-accessible settings disclosure. The game hides both NOVA and the scene before revealing the scored grid. The debrief retains the JSON export and presents round details in four expandable planet sections.
- Added distinct animated arrivals and environments for Lumen, Aqua, Ember and Nebula, plus departure, hyperspace, score-independent beam-up scenes and the final celebration. Motion can be skipped or reduced.
- Bound timeouts to their active round and made navigation callbacks single-use for their scene. Each round now has a planet- and round-specific cue. The final dialogue and celebration require all twelve timeouts and a completed replay. In the prior release, manually invoking a saved Nebula round-one callback twice jumped the live view directly to round three, then replay rejected the invalid progression. Normal progression in that release did not reproduce the reported early farewell. Prior native tests compared speech with the current subtitle. The revised tests independently specify the expected cue.
- Native voice recovery retries provider interruptions that occur before a word boundary, prefers a local voice that recently completed a cue, and retains subtitle and replay fallback. The controller discards obsolete utterance callbacks on scene changes.
- All 52 Python tests and 26 standard Edge checks passed. Eight browser fixtures matched the independent Python feature extractor. The optional three-round timing check preserved 20,000 ms per round and measured 2.8–5.5 ms of browser timeout delay. Responsive checks passed at 1024×768, 1366×768, 1920×1080, 820×1180, 390×700, 320×568 and 667×375. A trusted keyboard check verified Enter, Tab and Escape with focus restoration. Screenshots are under the ignored `tmp/astro-rescue-review/phase56/` directory. The scoring and protocol modules, scored alien styling, capture anchors, feature extraction and EEG modules were preserved.
- The final native Edge run passed all 27 checks with one initial user activation. It verified 20 narration checkpoints and final replay over all 240 seconds of scored time. Nebula round 2 had its own completion cue, and the farewell first played after round 3. The run recorded zero speech requests, starts or word boundaries during scored grids. Native behavior on other browsers and voice providers remains unverified.

### Virtual EEG acquisition and local website interface

- Implemented a seeded, multichannel source with configurable rates, duration, band amplitudes and noise. It schedules timestamped packets and supports interruptions, dropped samples, flat and missing channels, and manual connection changes. The common source contract uses the original Phase 4 sample type.
- The localhost monitor and versioned JSON API expose waveforms, availability, quality, feature matrices and research model incompatibility. Live quality describes the trailing 20-second preview. Final quality and feature aggregation cover the acquired session. The simulator loads no models. The original inference gate rejects synthetic provenance independently.
- In the 20-second 128 Hz synthetic checks, normal data yielded 7 valid and 2 rejected windows. High noise and two flat channels each yielded 0 valid and 9 rejected. Periodic drops removed 160 packets and split the input into spans too short for any window. A four-second interruption dropped 512 packets and yielded 2 valid and 4 rejected windows. A 120-second run at 512 Hz and 16 channels processed all 61,440 generated packets.
- All 63 Python tests passed, including 11 virtual acquisition tests and the Astro Rescue browser-parity fixtures. The Edge monitor check verified the live waveform, features, flat-channel detection, disconnection and responsive layout at 1280×800 and 390×844. Astro Rescue passed all 26 standard checks plus the optional real-clock timing and full twelve-round native narration checks.
- The monitor is local, uses the installed Phase 4 dependencies and keeps one synthetic acquisition in memory. Paced BALLADEER replay, deployment of Suha's website, physical recording and cross-device synchronization remain open. See the [launch instructions and integration contract](docs/architecture/VIRTUAL_EEG.md).
- Phase 8.1 was saved as `52b2a21ffb7fc3e765c324f655eee538f0d5fc90` on `origin/feature/model-integration`. The checkout matched GitHub and was clean before Phase 7.1. The release passed 63 Python and 26 standard Edge checks. The original inference gate confirmed synthetic input was ineligible.

### Phases 7.1 and 7.2 retrospective behavioural modelling and fusion

- Reverified 150 game summaries, retained 131 definite assessments (45 no, 86 yes), and evaluated hits separately on their 73-person definite subset. The core logistic behavioural AUROC was .743 versus .628 for age-only. The hit subset showed no benefit from adding hits and no specificity at the fixed threshold.
- Reused Phase 4 processing on 113 exact participant/task/session EEG pairs and experienced zero extraction failures. Models used the same participant-separated splits within each hardware stratum. EPOC X 128 Hz had 60 paired participants and EPOC Plus 128 Hz had 50. EPOC Plus 256 Hz had three pairs and insufficient class support. All feature archives were stored outside Git and evaluation scores remained in memory.
- Equal and quality-guided fusion had pooled AUROC .768 and .766 in EPOC X, versus .760 for age and .761 for EEG. EPOC Plus fusion gave .580, versus .655 for behaviour-only. Quality weighting produced no measurable advantage over equal weighting. Zero usable EEG coverage dropped the EEG branch, and the function withheld when both branches were absent. Poor-quality stress results differed by cohort.
- All 71 Python tests passed, including eight new tests for exact matching, participant isolation, feature and label eligibility, metrics, and missing or incompatible modalities. Repeating the real-data evaluation produced byte-identical aggregate JSON. This is an internal session-level evaluation using real BALLADEER recordings only. Existing EEG models, Astro Rescue and the simulator/website interface were preserved. See the [methods, results and integration interface](docs/experiments/BALLADEER_BEHAVIOURAL_AND_FUSION.md).
- Phase 7 was saved as `1512c1530bdf39dcda880b0463e09cdc8192f429` on `origin/feature/model-integration`. All 71 Python regressions passed at the approved checkpoint. The branch was synchronized and clean before integration work.

### Local integration for the December 14 review

- The same-origin demo links Astro Rescue and virtual EEG with the game-owned UUID. It starts acquisition after practice, finalizes it after the game ends, replays game features, and exports a versioned summary with synthetic EEG quality and features. An occupied simulator leaves the game playable and the summary reports EEG unavailable.
- The summary carries software clock-probe information and game anchors. Inconsistent probe intervals withhold the mapping. The demo emits no live research prediction and uses no camera or physical sensor. A future webcam adapter can supply session-bound derived summaries. Suha's branch was unavailable locally and remotely at inspection and was left untouched. See the [demo launch and integration contract](docs/architecture/DEMO_INTEGRATION.md).
- All 72 Python regressions and 26 standalone Astro Rescue checks passed. The accelerated Edge integration run verified the website bridge, JSON download, incomplete game-only fallback, webcam availability and inconsistent-clock rejection. The unaccelerated Edge run completed 12 rounds and 240 scored seconds, produced 118 usable simulated EEG windows, and mapped 38 game anchors. All twelve round starts were within the nominal simulated acquisition schedule.
- The approved integration was saved as `d39467ca9a87dda8595f5eaefff4e6a7021f0023` and pushed to `origin/feature/model-integration`. All 72 Python regressions and the accelerated integration check passed before the commit. The branch was clean and matched GitHub before Phase 8.2.

### Phase 8.2 archived BALLADEER EEG replay

- Added read-only replay for archived Attention Robots Desktop EPOC X 128 Hz recordings through the Phase 4 loader. The monitor labels synthetic, archived and unavailable physical sources separately. It uses the recorded sample timestamps for pacing, preserving scalp values, native channel metadata, timestamp gaps, counters and the optional original clock.
- The opted-in catalog exposed 71 opaque recording choices. Fifty-nine had a verified gameplay summary from the same archived participant, task and session folder. Replay IDs are separate from live game IDs. The demo continues with EEG unavailable if a replay occupies the simulator. It never attaches archived gameplay to a live session. Classifiers were not loaded or evaluated.
- A complete real archive produced 37,651 original rows, 142 usable and 4 rejected windows, with exact recording-median and support-count agreement against the offline Phase 4 pipeline. The archived source checksum was unchanged. Edge verified real-time playback, the archival label, historical pairing and switching back to synthetic. All 78 Python tests passed.
- A separate full real-clock Edge run completed 295.882 seconds of replay and delivered all 37,893 declared rows, with 138 usable and 9 rejected windows. All 26 standalone Astro Rescue checks passed. The integrated archive-occupied regression completed the synthetic game and kept the unrelated replay out of a second game's summary.
- Resolved a local monitor startup conflict on port 8760. Several Windows listeners had served newer monitor files with stale API code, so the catalog returned 404 and the state lacked replay fields. Restarted one exclusive listener against the verified local dataset. Edge selected an archive, streamed 1,031 rows, switched sources and stopped cleanly. The API listed 71 choices, a duplicate launch was rejected, and all 79 Python tests passed.
- The approved replay was saved as `61639d774a8ca376c3ec0bcb7ac2d2ccd3160c2f` and pushed to `origin/feature/model-integration`. The checkout was clean and matched GitHub after 79 Python tests, 26 standalone Astro Rescue checks and the archive-occupied integration regression passed.

### Phase 6 local webcam observations

- Added opt-in local camera capture, sampled-frame quality checks, neutral-reference-relative head orientation and derived-only summary export. The app uses checksum-verified local MediaPipe assets and never requests audio. It releases capture on stop or tab exit and clears the preview. [Launch and webcam handoff](docs/architecture/WEBCAM_OBSERVATIONS.md)
- The optional app interface binds observations to an anonymous UUID and rejects foreign-session summary requests. Astro Rescue, EEG, fusion, and Suha's branch were left untouched. Webcam observations do not establish gaze, attention, clinical status or external timing.
- All 79 Python regressions and four webcam browser checks passed. Edge exercised the local model with a browser-generated stream of the vendor fixture, including a neutral reference and session switching. A separate fake-device check reached the native media API, requested no audio, made zero external resource requests during capture, released the track and fitted the mobile viewport. No physical camera or participant was used.
- Enabled the `Mirror camera` display toggle by default and draw single-face landmarks in the same display layer as the video. All four Edge webcam checks passed, including shared overlay geometry with letterboxing and at mobile width, unchanged raw video pixels and landmark mask, and unchanged derived measurements when toggling.
- The manually approved module was pushed as `17d8fb18e0803b62eccc6ccc86db1781e2ab994c` on `origin/feature/model-integration`. The local and remote hashes matched and the checkout was clean before Phase 10. All 79 Python regressions, four webcam Edge checks, 26 standard Astro Rescue checks, both 27-check real-clock and native narration runs, and the archive-occupied integration check passed at the checkpoint.
- Limits include the supported hardware stratum, strict primary timestamp order and local read-only operation. Historical timestamps remain private. Exact event synchronization, physical capture and clinical validation remain open. See the [launch and interface guide](docs/architecture/BALLADEER_EEG_REPLAY.md).

### Phase 10 local review portal

- Added a localhost website that embeds the approved demo and adds optional session-bound webcam measurements. It serves the simulated EEG monitor on the same origin and keeps historical replay on its separate server. Completed game, EEG, webcam and fusion modules were preserved.
- Reports use the versioned `qraftnet-demo-report-v1` schema. An explicit save writes only projected aggregate fields to ignored local SQLite. The browser can reopen a report and print it. Raw EEG, camera frames, landmarks, participant records, waveform timestamps, feature vectors and model predictions stay outside the report database.
- All 84 Python tests passed with the eight exported Astro Rescue browser-parity fixtures. The accelerated Edge portal check completed all twelve rounds, recorded two valid simulated EEG windows in the shortened run, left the absent webcam unavailable and withheld the inconsistent clock mapping. It verified explicit save, reopen after reload, the print control and prediction withholding.
- The unaccelerated Edge portal run completed all twelve rounds and 240 scored seconds, produced 117 valid simulated EEG windows and estimated the software clock mapping for 38 game anchors. A generated webcam stream supplied derived frame measurements through the same game UUID and was released at debrief. The saved report reopened from SQLite and withheld predictions.
- Edge reopened the stored report on a restarted server, rendered it to a PDF, and showed no horizontal overflow at 320, 390, 768 and 1366 pixels.
- The portal is a local demonstration. Study use requires consent, authentication and access controls, independent validation and validated synchronization. The research fusion results remain retrospective. See the [portal integration and launch guide](docs/architecture/DEMO_PORTAL.md).

#### Phase 10 manual review corrections

- Reproduced a zero-round `layout_change` interruption using the earlier geometry at 1440×600. The scored grid extended to 548 px in a 540 px iframe. The corrected layout reached 540 px inside a 579 px iframe and opened Lumen round 1. The fix reserves viewport space, resets briefing scroll and checks the settled bounds before onset. A layout change during a scored round still interrupts it.
- The webcam panel now explains camera state, face count, image quality, tracking coverage and observation availability. Signed yaw, pitch and roll require a neutral reference and a usable latest sample. The mirrored preview remains available. Signed-axis tests use known rotations, with unavailable angles after a rejected frame.
- The portal now offers synthetic EEG, archived BALLADEER replay and no EEG, with physical hardware disabled. The former launcher did not supply the Phase 8.2 catalog. The corrected launcher accepts a read-only dataset path. The portal opened 71 opaque choices and the browser archive check processed 1,277 native samples and two valid windows. Its report displayed a separate replay ID and withheld a live clock mapping and predictions.
- The report now shows EEG quality, feature availability, channel-average spectral entropy and relative theta, alpha and beta power, alongside the actual replayed game counts and available webcam observations. New game sessions clear the active report display and claim a historical replay only once. SQLite omits raw values, subject identifiers, exact timestamps and feature vectors.
- All 85 Python tests, 26 standalone Astro Rescue checks and four webcam checks passed. Edge completed twelve real-clock rounds and 240 scored seconds with 117 usable simulated EEG windows and 38 software timing anchors. The browser also verified no-EEG mode, persistence across reload and the print action. A separate accelerated browser pass used native camera permission and recorded 46 sampled frames, 12 with a usable pose. No neutral-reference angles were recorded in that pass.
- A final native-camera Edge run completed all twelve rounds in 240 scored seconds. The camera supplied 1,120 sampled frames and 82 usable-pose frames, then released its track at debrief. The simulator produced 118 valid windows and one rejected window, and the report retained the software mapping for 38 game anchors. No neutral reference was set. The latest archive test persisted its separate historical quality and band-power results. Edge printed that report to PDF and checked it at four viewport widths.
- The corrected local review server uses port 8785 because port 8780 had an existing listener. Screenshots and local test results are under the ignored `tmp/phase10-review/` directory. Phase 10 remains uncommitted for manual review.

#### Full-page assessment and interruption diagnosis

- The supplied PDF is a saved report from the prior portal. It shows an incomplete varied-rule game, zero of twelve scored rounds, zero scored seconds and two anchors. In the producing game code, a layout, visibility or exit interruption during a round requires a recorded preparation and interruption. Two anchors are consistent only with the between-round `operator_stop` path before Lumen round 1 preparation. The report stores no viewport or raw event reason, and the exact prior screen and input that activated the control remain unavailable.
- The portal now opens the game at `/assessment/` in the same top-level tab. The original game document uses the full viewport with reused EEG, webcam, timestamp and scoring logic. The optional camera is configured before play, acquires without displaying its preview during gameplay, and releases at debrief. Returning from debrief keeps the finalized report as a tab-local draft until an explicit save.
- Added an on-page interruption explanation and technical details in the game export and browser tab. The diagnostic distinguishes an out-of-bounds grid at onset, scroll clipping, resize, visibility, page exit and operator stop. The scored-round guards remain in place. Between-round operator stops now require confirmation in the dedicated assessment.
- The user identified maximized Microsoft Edge at 100% zoom and started a manual playthrough. The prior failed report did not record its pixel dimensions. The launch page now shows the browser viewport in CSS pixels for a matched verification run.
- The user subsequently completed all 12 rounds and 240 scored seconds manually through the full-page assessment.

#### Scored webcam measurements

- The user's first complete PDF showed tracking and adjacent head movement, with no neutral-relative fields. The preflight camera capture was recreated when assigned the game UUID, which discarded its reference. The summary also used the last periodic read instead of snapshotting the camera before release.
- The full-page setup now visibly confirms neutral calibration and retains only the reference when binding the same camera to the game UUID. The final snapshot runs before media release. Scored summaries use logged round onsets and deadlines, with separate aggregate results for the session and each started round. No calibration frames, tutorial frames or break duration enter those summaries.
- The technical report lists tracking coverage, valid signed orientation measurements, near/away estimates and movement events per observed minute. Unsupported values remain unavailable. Time estimates exclude invalid frames and gaps over 500 ms. Frame images, landmarks and reference matrices stay in the browser.
- All 86 Python tests, 26 standalone Astro Rescue checks and five webcam checks passed. The calibrated fixture run completed 12 rounds and 240 scored seconds using real time. It accumulated 959 usable scored poses, retained signed measurements in all 12 rounds, and saved estimated near and away times of 117.55 and 119.82 seconds. The report reopened from SQLite and printed to PDF. The user verified that yaw, pitch and roll are visible in the physical-camera preview. They have yet to complete a new physical-camera playthrough and verify its saved PDF.

#### Family report

- Added general next steps for families to the on-screen report and family PDF. Every session shows the same wording. Gameplay scores, camera measurements and model results have no role in selecting or displaying the guidance.

- Added a plain-language default report and separate technical print view. The family report explains matching and non-matching picks over time by comparing the first and last three completed rounds when six or more rounds are available. It links saved round scores to calibrated camera measurements by round ID and describes coverage, near/away estimates and movement frequency only within scored play.
- The report names the selected EEG source and explains its availability and limitations. Simulated values and archived research recordings do not measure this player's brain activity. Older reports remain readable with the fields they originally recorded.
- All 87 Python tests passed. Edge checks passed for no EEG, genuine archived replay and an interrupted assessment, including report persistence. A real-clock calibrated camera-fixture run completed 12 rounds and 240 scored seconds. Its saved family report reproduced the expected change from 3 to 9 matching picks and from 3 to 0 non-matching picks across the comparison groups. Edge checked PDF rendering and viewport widths from 320 to 1366 pixels.
- The latest report saved through the live portal contains 12 completed rounds, 240 scored seconds, ready camera calibration and signed orientation measurements across 12 webcam round records. The portal stores derived measurements without camera device identifiers. The report and its source data remain local.

#### Historical BALLADEER review demo

- Verified one exact participant, task and session match between released Robot Game scores and a complete EPOC X 128 Hz recording. The replay passed the saved EEG model's preprocessing, channel order, feature schema and quality checks. The original block scores and de-identified single-case output are in ignored local storage.
- Ran the saved Phase 4.6 random forest and its age-only and prevalence comparators. The case is an inference example. The available files contain no saved case-level held-out prediction or compatible behavioural or fusion estimator. The aggregate evaluation remains separate, including the inconclusive incremental value over age and absence of measurable advantage from quality-guided fusion over equal weighting. [Reproducible demo command](docs/experiments/HISTORICAL_BALLADEER_DEMO.md)
- Repeated the historical command and reproduced the exact local JSON output. Verified that Git ignores the output and tracks no model artifacts. All 87 Python regression tests passed.

## 5. Technical Decisions
- Programming language: Python. Use Python 3.12 for compatibility.
- Local environment: .venv uses Python 3.12.10. Phase 4.2 dependencies are pinned in requirements/eeg.txt.
- Version control: Git and GitHub
- Development: Codex
- Planning and research: ChatGPT
- Proposed architecture: local-first capture, clock-verified windows, device-specific EEG adapters, optional local camera processing, calibrated late fusion and abstention, and researcher-reviewed reports.
- BALLADEER audit: Python 3.12 standard library, read-only local inputs, aggregate output, and explicit technical QC thresholds. Session pairing and event synchronization require different evidence.

## 6. Datasets
- BALLADEER: Public Figshare v2, CC BY 4.0. The supplied archive and extracted copy were inspected in place. See [the research and inventory report](docs/research/BALLADEER_RESEARCH.md) for reproducible audit instructions.
- Matched the local ZIP against both Figshare version checksums and verified 1,927 extracted entry sizes. Audited all 683 EEG CSVs and 108,768,505 rows, and verified 546 baseline pairs across 153 unique participants. Eleven participants pass the stricter artifact sensitivity screen. Exact event synchronization is unverified.
- Local records support EEG and behavior research with task-specific pairing checks. Tobii gaze is available in limited forms. The proposed webcam branch and local population validation require paired data with the intended setup.
- [Feature mapping](docs/research/DATASET_FEATURE_MAPPING.md) and [limitations](docs/research/DATASET_LIMITATIONS.md) document source definitions and decisions for later research.
- Additional EEG datasets: To be investigated

## 7. Experimental Results
See the [Phase 4.4 baseline report](docs/experiments/EEG_BASELINE_RESULTS.md), [Phase 4.5 detailed evaluation](docs/experiments/EEG_MODEL_EVALUATION.md) and [Phase 7.1/7.2 retrospective evaluation](docs/experiments/BALLADEER_BEHAVIOURAL_AND_FUSION.md). EEG's incremental value beyond age and the advantage of quality-aware fusion over equal weighting remain inconclusive. The research models have no clinical or independent external validation.

## 8. Known Issues
- Both official Figshare versions have identical archive checksums. Their 158 participants reconcile exactly to the local task folders. The paper reports 164 participants, and public sources do not explain the six-person difference in the comparison recruitment count. Recruitment group and assessment status encode different outcomes.
- Same-session paths identify 153 unique candidate participants. Available timing data do not independently validate event-level lag or drift. The Robots block exports and Tobii object logs do not supply a shared trigger.
- The local Robots block-speed fields are reproduced by four `maxBots` triplet means. The mapping to the publication's session score, position semantics, per-session stimulus layouts, error aggregation and release build remain unresolved.
- The intended temporal outcome, EEG hardware specification, independent synchronization anchors and use-specific EEG window decisions remain open.

- Phase 4.2 uses offline forward-backward filtering. Artifact spillover, window threshold sensitivity, and applicability to causal analysis remain open.

## 9. Next Step
Review the Phase 10 local portal and report contract before approving a merge. Keep archived replay separate from live observations. Research deployment requires independent validation.

## 10. Development Log

### 08 December 2026
- Decided to restart QRAFT-Net from scratch.
- Previous implementation will not be reused automatically.
- Completed and verified the local Phase 1 setup. Dataset research, implementation, and experiments remain pending.

- Pushed Phase 1 commit fe8d9a53565b2267b30e3305e5431c92bb69ac73 to origin/main and verified the local worktree was clean with matching local and remote hashes before starting Phase 2.
- Produced the three Phase 2 research documents after reviewing the literature, official release metadata and supplied local files. No training or implementation was undertaken.

- Completed the full BALLADEER audit using the aggregate-only scripts/audit_balladeer.py. The full scan, targeted 256 Hz counter recheck, behavior-only validation and synthetic fixtures passed. Added verified cohort, EEG, pairing, timing, scoring and gaze results to the existing research documents. Reviewed deliverables for publication and replaced machine-specific paths with local configuration variables.

- Pushed Phase 2 commit 83d71ab7a0080725675c66c0ba14abdc3c8c4080 to origin/main. Verified a clean and synchronized worktree before starting Phase 3.
- Documented the proposed architecture, data contracts, fusion, validation, and implementation sequence. See [architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) and [implementation plan](IMPLEMENTATION_PLAN.md). Implementation, data collection and model evaluation remain pending.
- Pushed Phase 3 commit 45dc622287098e7e2b6f0e2a79f020eadd27f271 to origin/main and verified a clean and synchronized branch before Phase 4.1.
- Implemented and verified the read-only EEG loader with synthetic fixtures and representative BALLADEER recordings. Phase 4.1 changes remain unstaged.

### 10 December 2026
- Reran 14 Phase 4.1 tests and pushed commit b3c06b668c147d8f499dfa4a5ba7fe3dc1a4c657 to origin/main. Verified the GitHub ref and clean working tree before starting Phase 4.2.
- Added Phase 4.2 filtering, native-rate window quality checks, a read-only aggregate CLI, dependency pins, synthetic tests and preprocessing documentation.
- Reran all 24 Phase 4.2 tests and pushed 9249a89044c069fe3f5123fc892433231dc64502 to origin/main. Verified a clean and synchronized checkout before starting Phase 4.3.
- Implemented EEG feature extraction, recording aggregation, optional private exports and synthetic and representative validation.

- Reran all 30 Phase 4.3 tests and pushed 6f3b478af276c7296b6acc81b94eafdc61b3735e to origin/main. Verified a clean and synchronized checkout before Phase 4.4.
- Generated private recording-only feature tables, audited class support before fit, and completed the grouped baseline comparisons. The Phase 4.4 changes remain unstaged.

- Reran all 38 Phase 4.4 tests and pushed 9d33c2afa3c1ce700a9da7d9d513ddeca38f9c0e to origin/main. Verified a synchronized clean checkout before Phase 4.5.
- Completed Phase 4.5 detailed internal evaluation and the roadmap amendment.

### 11 December 2026

- Reran all 42 Phase 4.5 tests, pushed commit `96d742cc1b7a2598af5410114850b51bcbc96233` to `origin/main`, and verified synchronization with a clean checkout before Phase 4.6.
- Saved the private Phase 4.6 research bundle and verified the five-recording integration path. Approved the Phase 4.6 release.
- Phase 4.6 was released as `fa3f3f75fb44c79cb0d99e9bfc60645fe97f6144`. Phase 5.1 was developed on `feature/attention-game` from that commit.
