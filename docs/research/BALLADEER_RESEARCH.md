# BALLADEER research and validation

Review date: 8 December 2026. QRAFT-Net studies temporal attention for research screening support. In the sections below, **Published** refers to the source literature, **Local** to the supplied copy, and **Proposed** to future QRAFT-Net work.

## Source, access and participants

**Published.** Trujillo et al., *A Multimodal Dataset for Neurophysiological and AI Applications*, Scientific Data 13, 436 (2026), describes cognitive tasks recorded with synchronized physiological measures to study sustained attention, inhibition and cognitive flexibility. Recruitment in Alicante, Spain ran from June 2022 through December 2024. The paper reports 164 participants aged 6–18 (mean 12.4), 62 clinically referred with DSM-5 ADHD and 102 community comparisons recruited through snowball sampling. The reported sex counts are 14 female and 48 male in the referred group and 52 female and 50 male in comparisons. Subtypes were collected inconsistently. The study excluded severe conditions that could affect comprehension or sensorimotor performance and reported a clinician-monitored medication washout for the original protocol. The authors report ethics approval and consent for anonymized release. [Dataset paper](https://www.nature.com/articles/s41597-026-06758-7)

**Release verification.** The Figshare v2 public metadata reports CC BY 4.0, no embargo, and one 13,633,870,282-byte ZIP. Cite the versioned release and attribute the creators. The bundled README advises academic and research use and observing third-party restrictions. The deposit license covers the deposited material. Rights to reuse proprietary tasks, manuals, or stimuli require separate confirmation. [Figshare v2](https://doi.org/10.6084/m9.figshare.28676042.v2) · [Figshare metadata](https://api.figshare.com/v2/articles/28676042/versions/2) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

**Local.** The extracted release was inspected in place. The local ZIP matches the deposited byte size. All 1,927 non-directory entries under the ZIP's main dataset directory exist in the extracted copy at the declared uncompressed size. The detailed audit below reports archive checksum verification and corpus-wide sample checks in addition to this file inventory. The bundled README labels itself 1.0. The metadata list contains 158 distinct pseudonyms, ages 6–18, mean 12.37, with 96 male and 62 female under the documented sex coding. The local file uses `user` as the key and contains age, sex code, group and assessment status. It has no handedness field. The detailed reconciliation below identifies which recruitment totals differ and which explanations remain unverified. [EEG curation preprint, §2.1](https://arxiv.org/html/2611.27970v1#S2.SS1)

| Local recruitment code | Total | Assessment yes | Assessment no | Undetermined |
| --- | ---: | ---: | ---: | ---: |
| 1, recruited with ADHD | 62 | 62 | 0 | 0 |
| 2, comparison recruitment | 96 | 26 | 50 | 20 |

## Protocol and task coverage

**Published.** Two assessment visits on different days included an interview, 3-minute CARAS-R, CogniFit and Robots on day one, then Slackline, d2-R, Nesplora and MATRICES on day two. Nesplora used AULA at ages 6–16 and AQUARIUM at 17–18. It used virtual continuous-performance tasks with distractions and measured responses and head movement. The local release has no separate folders for Nesplora or the other standardized assessments. [Dataset paper, Methods](https://www.nature.com/articles/s41597-026-06758-7#Sec2)

| Task | Published instructions and timing | Local behavioral coverage |
| --- | --- | --- |
| Slackline L1, L6, L11 | Press for one matching flag, either of two target flags, or after the second flag in the correct order, respectively. Fixed onsets, flags shown for roughly 2 seconds, and avatar feedback. Each selected level lasts about five minutes. The full game has 15 levels across three difficulty blocks, with tutorials and later-level distractors. | Event tags and shared schedule. Exactly 51 scheduled entries per level, spanning seconds 2–300, 3–300 and 2–301, respectively. These are stimulus entries and include nontargets. |
| Attention Robots Desktop | Timed visual search. Select upright robots with exactly two arms regardless of arm placement. Fourteen rows of 47 items, 20 seconds per row, with a sound/highlight at transitions. Re-clicking revises selections. A tutorial and practical example checked understanding in the behavioral study. | Four blocks of summary data and gaze object observations. No item-level click timeline in the observed game summary schema. |
| CogniFit | Third-party adaptive exercises covering attention, perception, coordination and problem-solving. The acquisition backend lacked a compatible event API. | EEG, acquisition metadata and wearable summaries. One header-only tags file supplies no events. |

The 2024 Slackline study is the original mechanics and behavioral reference. The 2025 Slackline study used age-stratified analyses and found that interpretation depended on age. The later Robots study measured preliminary convergence with d2-R and did not establish interchangeability. Its session duration includes more than the scored rows. A separate study compares desktop, virtual and augmented Robots environments. Only the desktop folder is present locally. [Original Slackline study](https://doi.org/10.1016/j.heliyon.2024.e26555) · [Slackline validation](https://games.jmir.org/2025/1/e65170/) · [Robots validation](https://games.jmir.org/2026/1/e80441/) · [Robots environment comparison](https://doi.org/10.1080/10447318.2025.2581259)

## Verified local file structure and pairing

The hierarchy is `<pseudonym>/<activity>/<Unix session folder>/<stream CSV>`. Root files include `users_demographics.json`, `slackline_flags_info.json`, `balladeer_embraceplus_data.csv` and the dataset README. The README's alternate schedule filename does not match the extracted copy. Platform metadata files are irrelevant to the analysis.

| Activity folder | EEG files | Gameplay or tags files | Eye files | Candidate EEG + gameplay folders |
| --- | ---: | ---: | ---: | ---: |
| AttentionRobotsDesktop | 132 | 150 game summaries | 145 | 129, including 126 with gaze |
| Cognifit | 131 | 1 header-only tags CSV | 0 | 0 |
| SlacklineLvl1 | 140 | 154 tags and 2 ancillary summaries | 0 separate | 140 |
| SlacklineLvl6 | 140 | 153 tags and 1 ancillary summary | 0 separate | 140 |
| SlacklineLvl11 | 140 | 151 tags and 1 ancillary summary | 0 separate | 137 |

Counts are files or candidate folders before QC. Slackline gaze is a focus category embedded in the event tags. No webcam video or independent video-derived features were found. Robots gaze covers Tobii object observations and `weight`, with no verified confidence calibration for that weight. Root wearable summaries use participant and activity, with per-minute EDA, pulse and PRV plus wear detection, temperature and respiratory fields where available. The bundled README documents pre- and post-task minutes. Those bins can support coarse research and cannot establish trial-level overlap alone. A separate native wearable derivative offers targeted follow-up. [Dataset paper, Data Records](https://www.nature.com/articles/s41597-026-06758-7) · [Task-aligned wearable derivative](https://doi.org/10.5281/zenodo.24252298)

**Proposed matching.** Join first by pseudonym, activity and session folder. Preserve device and filename provenance. Exact filename suffix equality found zero Robots EEG/game matches and just 44, 43 and 39 CGX/tags matches in L1/L6/L11. Folder membership establishes candidates. Check start and stop, units, offsets, drift and coverage before assigning shared time windows. Reject ambiguous pairs and report matched, unmatched and rejected counts by task. The detailed clock checks below quantify why event-level synchronization remains open.

## EEG acquisition and initial quality checks

**Published and locally corroborated.** Slackline used a dry CGX Quick-32r at 500 Hz. The local header and the curation preprint identify 29 scalp channels, an A2 field and two ExG fields. The paper's count of 30 EEG channels uses a different counting convention. Keep A2 and ExG separate from the scalp analysis set. Accelerometer axes, packet counter and trigger are ancillary. Robots and CogniFit used 14 saline-contact channels on Emotiv EPOC X/Plus. The original paper reports device capabilities of 64–256 Hz. The local preamble identified 128 Hz in 128 Robots and 128 CogniFit files, and 256 Hz in four Robots and three CogniFit files. The two systems differ in montage, reference and hardware conditioning. Emotiv exports include vendor filtering and device metrics. CGX has minimal hardware filtering. [Dataset paper, Methods and Technical Validation](https://www.nature.com/articles/s41597-026-06758-7) · [EEG curation preprint, Tables 2 and 7](https://arxiv.org/html/2611.27970v1)

- **CGX scalp fields in recorded order:** AF7, Fpz, F7, Fz, T7, FC6, Fp1, F4, C4, Oz, CP6, Cz, PO8, CP5, O2, O1, P3, P4, P7, P8, Pz, PO7, T8, C3, Fp2, F3, F8, FC5, AF8.
- **Emotiv scalp fields in recorded order:** AF3, F7, F3, FC5, T7, P7, O1, O2, P8, T8, FC6, F4, F8, AF4.

**Local sample QC.** One deterministically selected CSV per condition was read end to end. Timestamp spans were about 305 seconds for the three Slackline files, 296 seconds for Robots and 1,952 seconds for CogniFit. All five sampled files had finite values in the tested amplitude fields and strictly increasing parsed timestamps. Sampled CGX logs had a median positive timestamp step near 0.24 ms but an overall rate near 500 samples/second, consistent with burst delivery. The sample counters advanced by one modulo 128 in those samples. Sampled Emotiv steps were near 7.8 ms. The subsequent corpus audit below covers every EEG recording and retains artifact flags as screening indicators. The source describes motion, saccades, poor contacts and electrode displacement. The curation study documents file exclusions and repairs. No dedicated resting EEG or recorded tutorial intervals are described. [Dataset paper, Technical Validation](https://www.nature.com/articles/s41597-026-06758-7) · [EEG curation preprint, §§2.2 and 4](https://arxiv.org/html/2611.27970v1#S2.SS2)

**Proposed synchronization.** Use task-local elapsed event times and a counter-derived CGX sample clock after confirming the start anchor and segment boundaries. The paper describes software timestamps referenced to a shared task start and says game events were not injected as CGX hardware triggers. Verify time origins and residual alignment error before event-locked analysis. Use EPOC timestamps and counters together, and test `timeChecked` units and origin before aligning gaze. With coarse verified alignment, use block-level features. Hold event-related EEG analyses until onset uncertainty is bounded.

See [feature mapping](DATASET_FEATURE_MAPPING.md) and [limitations](DATASET_LIMITATIONS.md).


## Detailed release verification and cohort reconciliation

The local ZIP's MD5 is `c7e7b5d57855ada4a380f667d1a5cf85`. Figshare lists the same 13,633,870,282-byte file and the same checksum in versions 1 and 2. Both the supplied and server-computed checksums for v2 agree with the local result. This verifies the downloaded archive against the published digest. The independent extracted-copy check used ZIP entry names and sizes. [Figshare v1 metadata](https://api.figshare.com/v2/articles/28676042/versions/1) · [Figshare v2 metadata](https://api.figshare.com/v2/articles/28676042/versions/2)

Every one of the 158 demographic records matches a task-folder pseudonym and vice versa. The paper and archive each report 62 ADHD recruits. The comparison recruitment count is 102 in the paper and 96 in the archive. Subtracting the published and archive aggregates yields a difference of four females and two males in the comparison group. This is an aggregate reconciliation only. The releases have the same archive checksum, so the discrepancy cannot be explained by a different ZIP in v1. No public flow table or release note identifies why the six records differ. The curation preprint independently uses the 158 available participants and reports 683 readable EEG files out of 790 expected participant-condition combinations, with 669 eligible recordings after its separate QC process. Its exclusions occur downstream of the release-level cohort difference. [Dataset paper](https://www.nature.com/articles/s41597-026-06758-7) · [EEG curation, §4.1](https://arxiv.org/html/2611.27970v1)

### Reproducing the detailed audit

Run the standard-library-only [audit script](../../scripts/audit_balladeer.py) from the workspace root. Set BALLADEER_DATASET_DIR and BALLADEER_ARCHIVE to your local extracted directory and ZIP. It reads the dataset and optional ZIP in place and emits aggregate JSON to standard output, with progress on standard error. It never writes files to the dataset or emits participant IDs, recording dates, file names or raw samples. The `--behavior-only` option skips reading the EEG samples.

```powershell
& .\.venv\Scripts\python.exe -B scripts/audit_balladeer.py `
  $env:BALLADEER_DATASET_DIR `
  --archive $env:BALLADEER_ARCHIVE `
  --expected-md5 c7e7b5d57855ada4a380f667d1a5cf85 --workers 6
```

### Timing tests and their interpretation

The external tag time divided by 1,000 minus `generalTime` estimates a wall-clock origin. Across Slackline L1, L6 and L11, the median within-file max–min spread of that estimate was 14.5, 14.3 and 12.4 ms, respectively. The worst spreads reached roughly 0.87, 0.89 and 0.87 seconds. There were 73 unusable outer clocks in L1 and 52 in L6. Elapsed time was still present for those events. In candidate pairs with a usable origin, the Unix session folder is roughly 309–310 seconds later in the median, consistent with an end/export-side identifier. The data do not establish it as a task-start marker.

Per the paper, the software intended to open the streams at the same task start, with no CGX hardware trigger injected for game events. The local epoch-style tags and device-relative CGX timestamps cannot be subtracted as if they shared an epoch. Use the packet counter to reconstruct relative sample time once hardware/clock semantics and discontinuities are resolved. A first-sample anchor is a hypothesis, and matching durations or a visually plausible overlap gives no independent bound on onset latency or drift. All 263 Emotiv recordings used epoch-like sample timestamps and the first and last CSV timestamps matched their header start and stop times to the displayed precision. This confirms export consistency within Emotiv. In the 126 Robots folders with both EEG and gaze, the EEG span exceeded the gaze span by a median 24.09 seconds, ranging from 0.29 to 273.68 seconds. This extent difference is not a start-lag measurement. The Robots game summaries contain no item times, and their gaze timestamps start at zero with no exported shared onset pulse. Coarse session pairing is possible. Event-level synchronization remains unverified. [Dataset paper, acquisition architecture](https://www.nature.com/articles/s41597-026-06758-7) · [Detailed scoring and gaze checks](DATASET_FEATURE_MAPPING.md)


### Full-corpus EEG audit and exact same-session counts

The audit streamed all 683 EEG CSVs and 108,768,505 sample rows. It checked the expected 14 or 29 scalp columns, row width, finite amplitudes, timestamp ordering, packet counters, long timestamp gaps, exact flat runs, constant channels and large amplitudes or steps. There were no read/schema failures, wrong-width rows, nonfinite scalp values, invalid sample timestamps, duplicate sample timestamps or backward sample timestamps. The EPOC counter modulus follows the declared rate and the vendor's one-second cycle. The 420 CGX files use a modulo-128 packet counter locally. A targeted rescan of all seven Emotiv 256 Hz recordings confirmed the 0–255 cycle, finite in-range counters and six discontinuous increments in three files. In total, Robots had 69 discontinuous increments across 21 files and CogniFit had 17 across 10 files. No CGX counter discontinuity or nonzero `TRIGGER` value was seen. [Emotiv CSV specification](https://emotiv.gitbook.io/emotivpro-v3/managing-your-eeg-data-recordings/exporting-an-eeg-data-recording/csv-files)

| Condition | EEG CSVs | EEG sample rows | Timestamp span min / median / max (s) | Files with gaps >100 ms | Files with flat channel ≥1 nominal s | Files with constant channel | Files with any step ≥500 µV | Files with any channel range ≥1,000 µV |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Robots | 132 | 5,206,389 | 279.30 / 292.97 / 535.54 | 21 | 9 | 0 | 62 | 120 |
| CogniFit | 131 | 38,791,592 | 1,058.76 / 2,228.05 / 3,238.46 | 10 | 31 | 0 | 119 | 131 |
| Slackline L1 | 140 | 21,388,417 | 304.88 / 305.00 / 308.72 | 1 | 24 | 14 | 121 | 140 |
| Slackline L6 | 140 | 21,385,693 | 304.72 / 305.00 / 308.77 | 1 | 28 | 15 | 128 | 140 |
| Slackline L11 | 140 | 21,996,414 | 304.89 / 305.00 / 1,134.79 | 6 | 40 | 15 | 130 | 140 |

A **baseline pair** requires a same-folder EEG recording and a parseable task behavior record. EEG must supply at least one nominal second's sample count, positive timestamp span, expected scalp fields, finite samples, valid counters and timestamps, and no malformed rows or backward timestamps. A valid behavior record means a well-formed Robots summary or a Slackline tag file with parseable task-elapsed events. Missing outer timestamps are assessed separately. A **strict pair** additionally rejects any flagged timestamp gap >100 ms, duplicate timestamp, counter discontinuity, exact flat channel run of one nominal second, constant channel, ≥500 µV step, ≥1,000 µV channel peak-to-peak range or vendor-flagged interpolation. The strict thresholds are a sensitivity screen. One suspect sample can flag a whole file regardless of usable content elsewhere. Its results should inform window-level review rather than automatically discarding the affected participants. See the published derivative for clinical-label-blind, window-based preprocessing and separate spectral and expert QC. [EEG curation, Methods and Results](https://arxiv.org/html/2611.27970v1)

| Condition | Candidate EEG + gameplay sessions | Baseline paired participants | Strict paired participants |
| --- | ---: | ---: | ---: |
| Robots | 129 | 129 | 11 |
| CogniFit | 0 | 0 | 0 |
| Slackline L1 | 140 | 140 | 0 |
| Slackline L6 | 140 | 140 | 0 |
| Slackline L11 | 137 | 137 | 0 |

**Deduplicated results.** Of 158 released participants, 156 have an EEG file. There are 546 baseline same-session pairs across 153 unique participants, 131 participants with all three Slackline levels and 107 with all four gameplay conditions. These counts equal structural candidate coverage because all 683 EEG files passed the baseline screen after applying the correct counter conventions. All 126 same-folder Robots EEG/game/gaze triples passed the corresponding schema and integrity screens. Eleven unique participants pass the strict pair sensitivity screen, all in Robots. Event-level lag and drift remain independently unverified for every pair.

Under a provisional shared-start assumption, the last logged Slackline event fell within the EEG timestamp span in all 414 pairs with a comparable outer tag clock summary (139 L1, 138 L6, 137 L11). The median EEG span beyond the last tag was 9.41, 13.40 and 26.39 seconds, respectively. These are relative coverage comparisons. The absolute tag-origin estimate was within 60 seconds of the first CGX timestamp in zero of those pairs, consistent with the different clock origins. A later analysis should require authoritative anchors or measure synchronization prospectively.

**Verification.** The full sample scan completed, and the seven 256 Hz files were rechecked with the documented rate-specific counter. Synthetic fixtures passed for clean and corrupted EEG, valid 128- and 256-count wraps, and a Slackline event with a missing outer timestamp. The independent behavior-only run reproduced scoring, onset and gaze aggregates. The script has no project package dependencies.
