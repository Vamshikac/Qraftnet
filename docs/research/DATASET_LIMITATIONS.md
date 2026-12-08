# BALLADEER limitations and QRAFT-Net decisions

## What the evidence supports

| Research component | Decision |
| --- | --- |
| EEG data ingestion, quality audit and feature definitions | Suitable starting material. Analyze device/task strata separately. The curated EEG derivative adds QC and interval provenance from the same underlying cohort. |
| Behavioral feature design | Slackline supports target-event and response analyses after reconciling schedule and logs. Robots supports block/session working-speed and error research once score semantics are confirmed. |
| Quality-aware fusion | Feasible as a research question for same-session subsets. Begin with Slackline EEG and tags and Robots EEG and summaries, with concurrent Tobii where verified. |
| Webcam and three-modality fusion | Requires a paired dataset containing webcam observations with EEG and gameplay from the same participants and task intervals. Tobii object observations can motivate a camera study. |
| Applicability to Indian children | Requires local evaluation with appropriately documented hardware, game, languages and an independent criterion. BALLADEER can inform the design and provide an external comparison domain. |

See the [source and inventory review](BALLADEER_RESEARCH.md) and [feature mapping](DATASET_FEATURE_MAPPING.md).

## Threats to validity and planned checks

| Risk | Implication and proposed check |
| --- | --- |
| Recruitment and labels | Paper cohort and release denominators differ. Recruitment group and assessment status encode different targets. Report inclusion and label definitions explicitly. Retain undetermined status separately. Avoid referring to the full comparison cohort as clinically confirmed controls. |
| Temporal target | A participant-level diagnostic or recruitment label cannot supervise moment-by-moment attention on its own. Specify a measurable endpoint such as prospective trial/block performance or independently rated intervals. Avoid deriving the label and predictors from the same response window. |
| Leakage and repeated measures | Hold out participants, including all sessions and windows. Fit transformations, quality calibration and thresholds within training partitions when evaluating future models. Evaluate temporal lead time and report participant-level uncertainty. |
| Missingness and synchronization | Device fit, discomfort, export choices and recording failure can change who is represented. Record eligibility, masks and rejection reasons. Compare coverage by task, device, age and group, and compare matched-only analyses with partial-coverage analyses. Measure alignment residuals on known anchors before using event-level features. |
| Task and acquisition confounding | Sampling, electrodes, reference, vendor filtering and duration differ with task. Restrict initial comparisons to task/device strata. Sensor motion and contact can correlate with behavior, and high-quality EEG can still be uninformative. Test whether quality-only or missingness-only predictors exploit cohort or device shortcuts. |
| Population and generalization | A single Alicante region, clinic referrals, community snowball controls, sex imbalance, broad developmental ages, exclusions and study medication conditions limit transfer. Indian children differ within and across regions in language, schooling and device familiarity. Evaluate comprehension, floor/ceiling effects, and subgroup coverage locally. Report uncertainty where sample sizes are too small. |
| Recording horizon | Two visits in one protocol and task-only EEG cannot establish longitudinal trajectories or stability of an individual's attention estimate. Repeated local testing and an independent outcome are needed. |

[Dataset paper, Methods and Limitations](https://www.nature.com/articles/s41597-026-06758-7) · [EEG curation preprint, §§2.1 and 5](https://arxiv.org/html/2611.27970v1) · [Slackline validation](https://games.jmir.org/2025/1/e65170/)

## Fusion and independently sourced datasets

For later evaluation, compare EEG-only, gameplay-only, ungated late fusion, and quality-guided fusion on the same participant-held-out matched cohort. Add a gaze branch where the window match is verified. Keep modality availability and technical quality explicit, evaluate natural and simulated corruption separately, and report performance and usable coverage together. Use temporal aggregation only after choosing an appropriate supervision horizon. Plan a missing-input fallback or abstention, and check whether reliability weights predict actual degradation rather than a device or recruitment group. This is a proposed test of complementarity under degraded data. No fusion experiment was run.

Independent EEG, camera or gameplay cohorts can support separate feature evaluation or external comparison if tasks, consent and labels are compatible. A shared diagnosis, age or row number provides no participant/session pairing. Synthetic pairing would distort cross-modal covariance and cannot validate a temporal fusion method. The curated EEG and wearable derivatives share the original cohort. They add provenance, with no independent replication cohort. [Curated EEG](https://doi.org/10.5281/zenodo.21982978) · [Task-aligned wearable derivative](https://doi.org/10.5281/zenodo.24252298)

## Hardware compatibility

The workspace specifies no acquisition model, electrode map, reference, native rate or clock interface for QRAFT-Net. Compatibility is unresolved. Obtain the acquisition specification before mapping channels. Compare actual electrode positions, reference and ground, units, ADC gain/resolution, sample rate and anti-alias filters, timestamp behavior, dropped-frame reporting and event-marker interface. A common resampling rate cannot repair a different montage or reference. For a low-channel device, restrict future comparisons to real common sites and feasible features. Compare shared features in a paired validation with the intended setup and verify synchronization latency on bench signals before any participant study.

## Next decision

QRAFT-Net needs a genuinely paired target-population cohort for EEG, gameplay and webcam research. Additional unpaired datasets are optional for separate modality work. Before any child data collection, obtain institutional ethics review and follow age-appropriate assent, guardian consent and data minimization under the relevant Indian guidance. Keep source data and identifiable recordings outside Git. Treat temporal attention estimates as research screening support. Clinical diagnosis is outside project scope. [ICMR guidelines for research involving children](https://www.icmr.gov.in/icmrobject/custom_data/pdf/resource-guidelines/National_Ethical_Guidelines_for_BioMedical_Research_Involving_Children_0.pdf)

The archive checksum and the full-corpus sample integrity screen are complete. The remaining scientific gates are independently bounded clock alignment, confirmation of shared trial schedules and unpublished score semantics, usable-window review for the intended analysis, selection of an independent temporal target and specification of the intended hardware. Review the Phase 2 documents before authorizing further work.


## Detailed validation boundaries

- **Release provenance.** The original ZIP checksum matches Figshare v2. The verified release itself contains 158 participants, and every local demographic entry has a corresponding task folder. The comparison recruitment count differs by six from the paper. There is no public participant-flow record tying specific omissions or their causes to this discrepancy. Device discomfort is an explanation the paper gives for stream availability, with no evidence that it accounts for the six-person cohort difference. [Paper](https://www.nature.com/articles/s41597-026-06758-7) · [Figshare v2](https://doi.org/10.6084/m9.figshare.28676042.v2)
- **Quality and pairing.** The raw audit checks file/sample integrity and flags signal anomalies using fixed, transparent thresholds. It does not classify eye, muscle, motion or environmental artifacts from waveforms or establish clinical suitability. A QC-clean same-folder pair is an eligible research candidate at session scale. No pair has independently verified event-level lag or drift from the available markers.
- **Original-game claims.** Match explicit task constructs and denominator definitions. Unknown Robots block scoring, target layouts and handling of corrections prevent exact backward reconstruction. A new task with complete labels and input timestamps can provide reproducible measurements under its own protocol, with psychometric and cross-task agreement still to be established.
- **Gaze claims.** Object-coordinate observations can inform coarse spatial attention hypotheses. The export has no validity flag, no signal-quality variation in weight, and no documented mapping from unobserved intervals to off-screen gaze. Webcam estimates require their own calibration and paired validation with the intended setup.
