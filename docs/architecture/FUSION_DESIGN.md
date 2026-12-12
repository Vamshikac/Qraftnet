# Quality-guided reliability-aware fusion

The deployment target is a research endpoint defined before recruitment. The proposed first temporal task is forecasting a response error in an upcoming verified fixed-duration target-detection block from earlier data. A task-derived forecast measures upcoming performance, and its interpretation as an attention measure requires an independent, age-appropriate comparator. Freeze the block duration, minimum exposure, lead time, threshold, and handling of interrupted blocks before fitting. BALLADEER group and assessment labels support separate cohort-level research hypotheses. They do not label within-person temporal state.

~~~mermaid
flowchart LR
    E["EEG features and QC"] --> Q["Eligibility by stream and interval"]
    G["Prior game features and QC"] --> Q
    W["Optional camera features and QC"] --> Q
    Q --> A["Eligible calibrated branch predictions"]
    A --> B["Quality-guided weighting"]
    B --> D["Coverage and uncertainty checks"]
    D --> Y["Estimate and uncertainty"]
    D --> X["Abstain or validated fallback"]
~~~

## Baseline and reliability method

Begin with regularized modality-specific predictors for the same endpoint, population and horizon. Fit calibration on participant-held-out development predictions. For each interval, compute an availability mask and a technical score per stream. EEG scores reference valid samples/channels and interference. Gameplay scores reference observed exposure, timing and input integrity. Camera scores reference usable frames and pose/calibration quality. Do not count poor task performance as poor data acquisition. Keep consent, unavailable hardware, poor quality, clock uncertainty and unsupported domain distinguishable.

Use equal-weight late fusion as the baseline. For the proposed quality-guided method, let calibrated branch probabilities be p_m and reliability weights be r_m ≥ 0. Set r_m to zero on failed eligibility and normalize the remaining weights within the available streams. The first candidate is the weighted mean of p_m with a small, prespecified monotone mapping from technical quality to weight. A learned constrained gate can follow only after quality perturbation tests and sufficient paired data. Fit any gate and final calibration on grouped out-of-fold predictions within development folds, and validate per availability pattern. Reliability scores do not represent probability of correctness, and correlated modality errors require empirical calibration.

## Missingness, uncertainty and release

| Situation | Proposed behavior |
| --- | --- |
| All streams ineligible or timing invalid for the intended combination | Abstain from that output, with a reason. An independently validated within-stream result can still be shown within its scope. |
| Exactly one stream eligible | Use its calibrated predictor only for an independently validated fallback domain and coverage regime. Declare the modality. |
| Two or three eligible streams | Combine only with validated clock alignment, device domain and availability pattern. |
| Discordant estimates, out-of-domain input, weak calibration or insufficient effective coverage | Apply a prespecified abstention policy. Report what was observed and why an estimate was withheld. |

Track branch disagreement, stream coverage, synchronization uncertainty and calibration by availability pattern. Use participant-level resampling to estimate uncertainty in validation metrics. For individual predictions, evaluate a grouped calibration method and interval or prediction-set coverage on held-out participants before surfacing it. Mark distribution shifts and unvalidated patterns as unsupported. Track risk–coverage and subgroup abstention. A group-level confidence interval does not substitute for an interval attached to an individual result.

BALLADEER can exercise modality adapters and coarse matched-session baselines. Hold event-level historical fusion until timing is evidenced. Train and evaluate a webcam-inclusive temporal fusion system only on synchronized, consented recordings with a common endpoint. Independent or unpaired cohorts can test branches separately. Linking participants by diagnosis, demographics or row order cannot establish cross-modal alignment. [Phase 2 limitations](../research/DATASET_LIMITATIONS.md)

The Phase 7.2 retrospective implementation evaluates released assessment status at session level. It uses held-out branch probabilities and a fixed weight from observed EEG coverage. This implementation accepts verified BALLADEER scores only. The experiments support the software path and leave a reliability-weighting benefit unestablished. [Phase 7.1 and 7.2 experiment report](../experiments/BALLADEER_BEHAVIOURAL_AND_FUSION.md)
