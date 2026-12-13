# QRAFT-Net ML progress

## 11 December 2026 — BALLADEER Attention Robots audit

Created and switched to local branch `ml-development` at verified commit
`fa3f3f75fb44c79cb0d99e9bfc60645fe97f6144`. Reviewed the repository instructions,
implementation plan, architecture, research and previous EEG experiments.
Phase 4.6 was already implemented and documented. This stage used the existing
audit and EEG header reader. It made no game, webcam or EEG module changes.

### Environment and input provenance

- Created an isolated repository-local `.venv` with Windows Python 3.12.6.
  Installed NumPy 2.2.6, SciPy 1.15.3, scikit-learn 1.6.1, joblib 1.4.2 and
  threadpoolctl 3.6.0 from the repository pins. All five packages imported at
  the pinned versions, and `pip check` passed. The requirements entry point
  is `requirements/eeg-models.txt`, which includes
  `requirements/eeg.txt`. The Phase 4.6 experiment used Python 3.12.10. Use the
  original matching runtime and dependency versions for the private persisted
  bundle if it is needed in a later integration stage.
- Searched Downloads recursively, including the Qraftnet, NeuroFocus,
  NEUROFOCUS_EEG and backup folders. Found no extracted BALLADEER metadata
  or GAME_DATA files and no ZIP of the published size.
- Official release: Trujillo et al., *A Multimodal Dataset for Neurophysiological
  and AI Applications*, Figshare v2, DOI `10.6084/m9.figshare.28676042.v2`.
  The public, unembargoed deposit uses CC BY 4.0. Its sole file is
  `BALLADEER ADHD DATASET.zip`, file ID `53280374`, 13,633,870,282 bytes,
  published MD5 `c7e7b5d57855ada4a380f667d1a5cf85`.
  [Versioned deposit](https://doi.org/10.6084/m9.figshare.28676042.v2) ·
  [Official metadata](https://api.figshare.com/v2/articles/28676042/versions/2) ·
  [Archive endpoint](https://ndownloader.figshare.com/files/53280374)
- Used HTTP byte ranges and the official ZIP directory to retrieve the two
  root JSONs (`users_demographics.json` and `slackline_flags_info.json`), all
  150 Robots `GAME_DATA` CSVs, and the header excerpts of all 132 Robots EPOC
  CSVs. Full entries were checked against their ZIP size and CRC, and exact
  HTTP range responses were verified. The full ZIP was never materialized, so
  its MD5 was not recomputed. The local view, retrieval script, and supplemental
  aggregate audit script are in the sibling `BALLADEER-local` directory outside
  the Git worktree.
- The download also retrieved some non-Robots entries before Figshare returned
  HTTP 429. Gaze files were outside the requested gameplay and EEG inventory.
  Only the Robots findings and release demographics are reported from this
  run. Use a full release or complete task-specific retrieval before reporting
  new Slackline or cross-task counts.

### Audit and eligible cohorts

Ran the existing `scripts/audit_balladeer.py` with `--behavior-only` against the
local view. It exited successfully, read no EEG sample rows, and returned 150
valid Robots summaries, 132 EEG header entries and 129 structural pairs. A
supplemental read-only check reused the gameplay validator and EEG header
reader to count exact joins, fields and label eligibility. The two checks
agreed on Robots coverage. The existing audit can be reproduced with the
repository venv and the local view root as the path argument to
`scripts/audit_balladeer.py <dataset-root> --behavior-only`.

The source demographics contain 158 unique `user` keys (88 yes, 50 no, 20
undetermined). Recruitment group and released `diagnosed` assessment status
are separate. Among Robots summaries, the demographics join is complete, and
each participant contributes one gameplay session. The join uses
`user` plus task and exact session folder for modality matching. Session
dates, file names, identifiers and recruitment codes are excluded from model
features. The assessment target is definite released yes/no status.

| Attention Robots cohort | Sessions | Participants | Yes | No | Undetermined |
| --- | ---: | ---: | ---: | ---: | ---: |
| Valid gameplay summary | 150 | 150 | 86 | 45 | 19 |
| Definite label, valid gameplay and age | 131 | 131 | 86 | 45 | 0 |
| Same-folder EEG and valid gameplay | 129 | 129 | 75 | 38 | 16 |
| Same-folder EEG, gameplay, age and definite label | 113 | 113 | 75 | 38 | 0 |
| Gameplay, age, definite label and all four hit fields | 73 | 73 | 58 | 15 | 0 |

| Robots structural EEG stratum | All pairs | Definite yes | Definite no | Undetermined |
| --- | ---: | ---: | ---: | ---: |
| EPOC X, 128 Hz | 70 | 31 | 29 | 10 |
| EPOC Plus, 128 Hz | 55 | 42 | 8 | 5 |
| EPOC Plus, 256 Hz | 4 | 2 | 1 | 1 |

The stratum counts establish header and same-folder compatibility. Final EEG
feature eligibility requires the exact join to private recording-level
summaries and a fixed technical quality rule. The searched folders yielded no
prior private QRAFT-Net EEG feature export or model bundle. The first candidate for the
matched comparison is EPOC X at 128 Hz, with up to 60 definite-label pairs.
The 256 Hz stratum has too few negatives for grouped cross-validation.

- All 150 summaries supply four finite, nonnegative exported speed values,
  four omission counts, four commission counts and a valid 14-element
  `maxBots` array. The core fields had no missing or blank cells. Test the 12
  block fields as the primary gameplay feature set. Treat the 14 row-progress
  values as a separate prespecified sensitivity feature set.
- Four hit fields were present together in 83 summaries and absent together
  in 67, for 268 absent cells. No blanks were found among present fields.
  Hits were available for 58 of 86 yes assessments and 15 of 45 no assessments.
  The definite-label subset with hits has a different class mix from the
  full eligible cohort. Exclude hits from the primary baseline. Compare the
  same complete-hit rows with and without the feature family in sensitivity
  analysis. Treat absent hits as unknown.
- In 148 summaries at least one exported speed was fractional. The existing
  audit found zero matches for the tested speed reconstructions from
  `maxBots`. Preserve the original names and avoid composites that require
  unverified scoring semantics. Astro Rescue scores have a separate schema
  and scoring protocol.
- Same-folder evidence supports session-level experiments. Available data do
  not establish item-level clock alignment or an independently observed
  temporal attention label.

### Proposed protocol for approval before training

1. Freeze eligibility, target, features, preprocessing, model candidates,
   metrics and random seeds before fitting. Use the 131 eligible Robots
   participants for the standalone gameplay study. Report a separate comparison
   on exactly the same EEG/gameplay/age-eligible sessions across all branches.
   Reuse compatible EEG summaries where available. Freeze the header stratum
   and quality rules before comparing outcomes and report the exclusion flow.
2. Use fixed stratified participant-grouped outer folds, up to five when
   class support allows. All sessions, tasks, recordings and derived windows
   from each participant stay within one fold. Assert group disjointness, both
   classes in each evaluation fold, and identical held-out participants for
   all matched models. Retain split assignments in private local storage.
3. Start with training prevalence, age-only regularized logistic regression,
   gameplay-only, EEG-only and a prespecified combined model. Use the same outer
   folds and keep the age feature confined to the explicit age and combined
   branches. A secondary gameplay-plus-age comparator can estimate EEG's
   incremental contribution alongside the four requested comparisons. Use
   regularized logistic regression as an interpretable starting baseline.
   Fit imputation, scaling and feature selection on training data only. If
   tuning, threshold selection or calibration is used, perform it inside
   grouped inner folds and apply the frozen pipeline to each outer test fold.
   Refit any EEG estimator within each outer fold. The full-cohort Phase 4.6
   bundle cannot supply held-out predictions on participants seen in its fit.
4. Report class support, balanced accuracy, AUROC, average precision with
   class prevalence, sensitivity, specificity,
   Brier score and model coverage. Report paired participant-level uncertainty
   for model differences and age-stratified sensitivity where support allows.
   Examine hits availability and technical QC as possible shortcuts. Preserve
   per-fold class counts and aggregate metrics while keeping per-person
   probabilities private. The results will describe internal retrospective
   assessment prediction in BALLADEER. External validity for Indian children
   and suitability for clinical use require independent evidence.
5. After approval for fusion, compare equal-weight late fusion against
   quality-guided fusion on the same held-out participants. Blend
   training-fold calibrated scores, include quality-only and missingness-only
   controls, and report natural missingness, controlled corruption and
   performance versus coverage. Virtual EEG and backend work have their own
   subsequent approval gates.

### Version control and remaining work

Check the working tree and staging area before any commit. Keep data, retrieval
outputs, private feature tables, models, split keys and predictions outside
Git. The staging area was empty. Git ignores the virtual environment and checked
dataset and artifact paths. The only repository change for this stage is this aggregate
progress report. Behavioural training, final paired-feature eligibility,
fusion, simulation, backend and database work remain pending.

## 11 December 2026 — Standalone Attention Robots behavioural baselines

### Cohort and method

Evaluated the audited cohort of 131 participants with one summary each and a
definite released BALLADEER assessment (86 yes and 45 no). Yes is the positive
research label. The primary input consists of the four original exported speed,
four omission and four commission fields. Age was an audited eligibility
criterion and was excluded from model inputs along with recruitment group,
participant and session keys. All primary feature cells were present and finite.

Used five shuffled, stratified participant folds with seed 42. The evaluator
asserts participant disjointness, both classes in each partition, and exactly one
held-out assessment per row. Models share the same folds within each comparison.
Fixed configurations before inspecting results. The dummy predicts the training
majority. Logistic regression uses L2 regularization (C=1), the RBF SVM uses C=1
and gamma=scale, the random forest uses 200 trees with minimum leaf size 2 and
square-root feature sampling, and gradient boosting uses 100 depth-2 trees with
learning rate 0.05. Logistic regression and SVM scale features inside each
training-fold pipeline. Tree models use the original feature scale. There was
no imputation, data-driven feature selection, hyperparameter search, threshold
optimization or calibration. Model-default class decisions were used for
threshold metrics. ROC-AUC uses the rank of the decision margin or positive
class score. Seeds, hyperparameters, class counts, all fold results and paired
deltas are in the [aggregate JSON](docs/experiments/ROBOTS_BASELINE_RESULTS.json).

### Primary held-out results

Values are mean ± sample standard deviation over five folds. Matrices sum the
held-out counts and use the order `[[TN, FP], [FN, TP]]`.

| Model | Accuracy | Balanced accuracy | Precision | Recall | F1 | ROC-AUC | Confusion matrix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Dummy | 0.656 ± 0.006 | 0.500 ± 0.000 | 0.656 ± 0.006 | 1.000 ± 0.000 | 0.793 ± 0.004 | 0.500 ± 0.000 | [[0,45],[0,86]] |
| Logistic regression | 0.687 ± 0.030 | 0.635 ± 0.057 | 0.748 ± 0.049 | 0.803 ± 0.085 | 0.770 ± 0.023 | 0.752 ± 0.048 | [[21,24],[17,69]] |
| Random forest | 0.740 ± 0.034 | 0.665 ± 0.064 | 0.754 ± 0.045 | 0.907 ± 0.067 | 0.821 ± 0.020 | 0.738 ± 0.077 | [[19,26],[8,78]] |
| RBF SVM | 0.725 ± 0.033 | 0.638 ± 0.056 | 0.735 ± 0.041 | 0.920 ± 0.076 | 0.814 ± 0.022 | 0.692 ± 0.151 | [[16,29],[7,79]] |
| Gradient boosting | 0.748 ± 0.066 | 0.681 ± 0.082 | 0.764 ± 0.057 | 0.895 ± 0.049 | 0.824 ± 0.045 | 0.746 ± 0.072 | [[21,24],[9,77]] |

The dummy predicted yes for all participants, yielding positive-class recall
of 1.000 and specificity of zero. All learned models improved mean balanced
accuracy and ROC-AUC over the dummy. Gradient boosting had the largest mean
balanced-accuracy gain (+0.181), and logistic regression had the largest mean
ROC-AUC gain (+0.252). Logistic regression had lower positive-class F1 than
the dummy. Primary learned-model specificity was 0.356 to 0.467. Fold SDs
describe variability across these internal splits. They are not confidence
intervals or evidence that one learned model is definitively superior.

### Feature importance and sensitivity

Computed permutation importance after fitting, only on each outer test fold
(20 deterministic permutations per feature and fold, scored by ROC-AUC drop).
`comisionBloque3` and `velocidadTrabajoBloque4` ranked first or second for
each learned model. For logistic regression their mean drops were 0.125 and
0.114, and for gradient boosting they were 0.094 and 0.107. Correlation and
small test folds can shift individual ranks. These are predictive importance
estimates and were not used to select features.

The table reports mean paired changes in balanced accuracy and ROC-AUC, in
that order. Class weighting and adding the 14 raw `maxBots` entries reuse the
primary splits. Class weights use training-label frequencies. Hits compares
blocks-only and blocks-plus-four-hits on the same 73 complete-hit participants
(58 yes, 15 no), using shared folds within that subset.

| Model | Class weighting Δ BA / ROC-AUC | Add maxBots Δ BA / ROC-AUC | Add hits Δ BA / ROC-AUC |
| --- | ---: | ---: | ---: |
| Dummy | 0.000 / 0.000 | 0.000 / 0.000 | 0.000 / 0.000 |
| Logistic regression | +0.031 / +0.001 | −0.033 / −0.035 | 0.000 / −0.006 |
| Random forest | −0.001 / +0.022 | −0.017 / −0.053 | 0.000 / +0.064 |
| RBF SVM | +0.011 / +0.058 | −0.011 / +0.033 | 0.000 / +0.007 |
| Gradient boosting | +0.009 / −0.004 | −0.061 / −0.025 | +0.016 / −0.007 |

Class weighting improved specificity for each learned model and reduced
positive-class recall. Weighted SVM had the largest specificity gain (+0.289)
alongside a recall reduction of 0.267. Adding `maxBots` reduced mean balanced
accuracy for every learned model. Hits yielded mixed results and apply only to
the observed complete-hit subset. Hit availability was more common among yes
assessments (58/86) than no assessments (15/45). The subset comparison cannot
establish the benefit of hits for the full cohort. The primary model inputs
and scores were frozen independently of these sensitivity analyses.

### Deliverables, verification and next stage

- Added [training](scripts/train_balladeer_robots.py),
  [inference](scripts/infer_balladeer_robots.py),
  [synthetic tests](tests/test_robots_baseline.py) and
  [aggregate results](docs/experiments/ROBOTS_BASELINE_RESULTS.json).
  The trainer accepts an external dataset root and aggregate JSON output path.
  Its optional explicit refit writes a local Joblib bundle outside the
  repository and refuses to overwrite an existing bundle. The logistic refit
  was specified independently of the evaluation result and is a reproduction
  artifact. Its in-cohort scores do not measure held-out performance.
- Inference accepts one original export and a trusted locally generated bundle,
  checks the feature schema and environment, and writes its uncalibrated score
  to an external private JSON. The result includes no identifier. Do not load
  untrusted Joblib files. The real-data smoke test confirmed the private output
  schema and decision-margin type without displaying the score.
- Results concern retrospective released assessment status in the Attention
  Robots cohort. They do not establish clinical validity, within-person
  temporal prediction, transfer to Indian children, or compatibility with
  Astro Rescue. Age may explain some behavioural association and merits the
  approved age-only and matched-input comparisons at the next stage.
- All 52 tests passed, including four new Robots tests. An independent
  evaluation rerun produced byte-identical aggregate JSON. Checked the report
  for cohort totals and absence of source participant and session keys.
- Private inputs, fitted models and inference outputs stayed outside Git.
  No changes were made to the game, webcam, EEG modules or
  `PROJECT_STATUS.md`. Await approval for the matched EEG-gameplay stage.
  Its first task is the exact participant, task and session join to compatible
  recording-level EEG summaries and freezing the EEG eligibility rule.

## 11 December 2026 — Matched EEG–gameplay comparison

### Exact-session audit and eligibility

Verified the repository remote and local `ml-development` at `fa3f3f7` before
editing. The approved standalone behavioural code and results were preserved.
Retrieved all 73 original Attention Robots EPOC X recordings and release
metadata from the official BALLADEER v2 ZIP already identified above. Verified
the HTTP ranges and each full entry's size and ZIP CRC. The raw subset and
all feature archives are stored outside Git. The full ZIP was not downloaded,
so the full-archive MD5 was not recomputed.

Joined by released participant key, task name, and exact session directory.
Verified stream filename participant prefixes, agreement between demographics
copies, raw EEG inventory equality with the previously retrieved EPOC X
headers, and metadata agreement for each recording. Excluded other devices and
rates from this prespecified comparison. Three of 73 EPOC X recordings lacked
an exact gameplay counterpart. The remaining 70 pairs contained 31 released
yes, 29 no and 10 undetermined assessments. Three pairs fell below 90% EEG
usable observed-sample coverage, including one undetermined and two yes
assessments. Sequentially removing undetermined assessments and then applying
QC left **58 participants and 58 exact sessions (29 yes, 29 no)**. The same
58 rows were available to all branches, and all contributed outer test results
once. The analysis does not assume event-level temporal alignment.

The unchanged EEG pipeline processed 73 recordings with zero extraction
errors. It produced 10,612 usable windows, rejected 356, and yielded 73
recording summaries with all 238 cells finite. Across 70 paired records, all
14 ordered scalp channels had the required support for all selected spectral
features. There were zero missing cells among 10,780 paired spectral cells.
Observed-sample coverage among the 70 pairs ranged from 48.7% to 99.0%, with
a median of 98.4%. Reported QC reasons cover filter-edge or short-run windows,
amplitude excursions and steps, and flat channels. Coverage uses observed
samples and cannot measure the number of packets that never arrived. Checked
observed row counts against the declared recording sizes. The gate also
requires at least three usable windows and three supporting windows per
selected channel-feature cell.

### Feature and model design

Reused the existing native-rate 128 Hz preprocessing and [EEG feature
definitions](docs/architecture/EEG_FEATURE_EXTRACTION.md), including the
0.5–40 Hz filter, quality-screened four-second windows, and two-second Hann
segments for Welch power spectral density estimation. The EEG input is 154
recording-level medians, 11 per channel: absolute and relative delta (1–4 Hz),
theta (4–8 Hz), alpha (8–13 Hz), beta (13–30 Hz), and low gamma (30–40 Hz)
power, plus the theta/beta ratio. Absolute power describes amplitude within
frequency bands. Relative power describes their share of the defined
broadband total. The ratio captures an additional spectral contrast and is
exploratory. Low-gamma values may be sensitive to muscle contamination and
the filter cutoff. These are research features, and individual bands or
ratios do not establish a diagnosis. The EEG pipeline estimates features
independently for each completed recording using fixed settings. It does not
fit population-level parameters across participants.

Used the original 12 exported behavioural block features. Compared fixed
L2 logistic regressions (C=1) for EEG alone, behaviour alone, age alone,
EEG+behaviour feature concatenation, behaviour+age, and EEG+behaviour+age.
Also ran a training-majority control and a late-fusion control averaging the
EEG-only and behaviour-only positive-class scores equally, with a fixed
0.5 decision threshold. The late-fusion scores are uncalibrated and were
not weighted by signal quality. All models shared five stratified
participant-level outer folds (seed 42). The standardizers and estimators
were fitted on training rows only. No imputation, feature selection,
hyperparameter tuning, threshold search or calibration was used. Comparing
these fixed models leaves open whether a different representation or model
could behave differently.

### Held-out results

Values are the mean ± sample standard deviation over five outer folds.
Confusion matrices sum held-out counts as `[[TN, FP], [FN, TP]]`.

| Model | Accuracy | Balanced accuracy | Precision | Recall | F1 | ROC-AUC | Confusion matrix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Training majority | 0.482 ± 0.025 | 0.500 ± 0.000 | 0.091 ± 0.203 | 0.200 ± 0.447 | 0.125 ± 0.280 | 0.500 ± 0.000 | [[23,6],[24,5]] |
| Age only | 0.618 ± 0.089 | 0.610 ± 0.098 | 0.624 ± 0.116 | 0.613 ± 0.168 | 0.610 ± 0.114 | 0.792 ± 0.109 | [[18,11],[11,18]] |
| EEG only | 0.585 ± 0.153 | 0.590 ± 0.151 | 0.614 ± 0.229 | 0.593 ± 0.180 | 0.588 ± 0.157 | 0.621 ± 0.171 | [[17,12],[12,17]] |
| Behaviour only | 0.671 ± 0.142 | 0.667 ± 0.144 | 0.670 ± 0.161 | 0.613 ± 0.236 | 0.635 ± 0.198 | 0.770 ± 0.050 | [[21,8],[11,18]] |
| EEG + behaviour | 0.655 ± 0.135 | 0.653 ± 0.139 | 0.648 ± 0.125 | 0.693 ± 0.132 | 0.669 ± 0.124 | 0.694 ± 0.178 | [[18,11],[9,20]] |
| Equal-weight late fusion | 0.638 ± 0.162 | 0.643 ± 0.160 | 0.673 ± 0.239 | 0.627 ± 0.174 | 0.635 ± 0.166 | 0.709 ± 0.134 | [[19,10],[11,18]] |
| Behaviour + age | 0.656 ± 0.098 | 0.653 ± 0.097 | 0.656 ± 0.114 | 0.620 ± 0.182 | 0.633 ± 0.145 | 0.753 ± 0.059 | [[20,9],[11,18]] |
| EEG + behaviour + age | 0.673 ± 0.122 | 0.670 ± 0.125 | 0.658 ± 0.119 | 0.727 ± 0.144 | 0.688 ± 0.122 | 0.693 ± 0.196 | [[18,11],[8,21]] |

Early fusion trailed behaviour-only by 0.013 balanced accuracy and 0.076
ROC-AUC. The paired 95% conditional bootstrap intervals were [−0.153, +0.120]
and [−0.237, +0.082], respectively. Equal-weight fusion also trailed behaviour
alone (−0.023 balanced accuracy and −0.061 ROC-AUC). Both fusion methods improved
point estimates over EEG alone, but the intervals included zero. Age-only had
the highest mean ROC-AUC (0.792). Adding EEG to behaviour+age increased mean
balanced accuracy by 0.017 and reduced ROC-AUC by 0.060, with both paired
intervals including zero. These comparisons do not show a consistent
incremental benefit from EEG. The analysis preserves both improvements and
declines across metrics.

The conditional intervals resample held-out participants within each fold and
class with common draws across models (2,000 draws, seed 410). They summarize
uncertainty for the fixed held-out predictions and fold assignment. They omit
training-set and external-site uncertainty. The sample is small relative to
the number of EEG features, and folds have only five or six people per class.
Reported results are internal, retrospective and specific to the supported
BALLADEER device, task, and eligible cohort. The label is released assessment
status. No event-level, clinical or local-population claims follow.

### Reproduction, inference and remaining integration

- [Aggregate results](docs/experiments/ROBOTS_MATCHED_RESULTS.json) contain the
  complete cohort flow, sampling rate, ordered channels, feature schema, QC,
  metrics, confusion matrices, fold support and paired differences.
- [Training](scripts/train_balladeer_robots_matched.py) accepts separate local
  gameplay/header and raw EEG roots plus private recording-level archives.
  Generate those archives with the existing
  [extractor](scripts/extract_balladeer_eeg_features.py) using `--recording-only`
  on the full Robots EPOC X subset. The training CLI verifies inventories again
  and writes aggregate JSON. Its optional `--private-bundle` refits the same
  fixed research models on all eligible rows after evaluation. Those in-sample
  scores do not constitute held-out evidence.
- [Inference](scripts/infer_balladeer_robots_matched.py) uses a private feature
  archive to find the exact original gameplay and EEG session. It verifies
  feature provenance, supported device/rate/channel order, and QC before
  returning uncalibrated scores to a private file. It withholds on insufficient
  coverage or support. Loading the private Joblib bundle requires explicit
  trust. Real-data smoke checks exercised an eligible response and a withheld
  response without displaying participant-level output.
- An independent raw-to-feature-to-report run reproduced the published
  aggregate JSON byte for byte. All 56 tests passed. The four new tests cover the exact-session index,
  rejection of duplicate session exports, EEG feature compatibility,
  missingness and QC, paired resampling, shared holdout accounting and a
  trusted local model round trip.
- Any quality-guided fusion study needs technical-quality scores and
  missing-input handling evaluated independently of the assessment labels,
  with equal-weight, unimodal, age, quality-only and availability-only
  controls. The strict gate leaves few low-coverage examples in this cohort.
  Controlled corruption can test software response, while natural-quality
  generalization requires suitable held-out data. Integration with the
  original game requires empirical feature compatibility and synchronized
  study data. Physical streaming, virtual EEG hardware and backend work
  remain separate stages.

## 11 December 2026 — Local multimodal integration

- Audited Qraftnet, the separate NeuroFocus Git checkout and the neighbouring
  non-Git EEG prototype. Left NeuroFocus's pre-existing changes and all data
  unchanged. Imported Astro Rescue and its schema and mapping documentation
  from Qraftnet's original game branch. Verified that each game asset exactly
  matches its source Git blob.
- Added a local browser session lab, a loopback Python service, an isolated
  optional MediaPipe camera worker, a synthetic headband/BioAmp/Arduino twin,
  and game adapters using the original event log and score calculation. The
  service aligns the streams to monotonic session time. It shows complete
  eight-second observations, camera coverage, blink and head-turn proxies,
  simulated EEG spectral summaries and technical quality, and a downloadable
  local report. Low-coverage webcam windows withhold orientation and
  linked-action measurements.
- Kept both historical result JSON files byte-for-byte unchanged. Astro
  Rescue and the synthetic EEG montage are outside those models' input
  domains. The application shows descriptive multimodal observations and
  withholds a combined attention score. The tested historical fusion methods
  still did not outperform gameplay alone on balanced accuracy or ROC-AUC.
- Added [the age analysis](docs/experiments/ROBOTS_AGE_SENSITIVITY.json).
  In the 58-person matched cohort, mean ages were 15.10 years for released no
  and 11.52 years for released yes. Fold-wise linear residualization reduced
  behavioural ROC-AUC from 0.770 to 0.556, EEG ROC-AUC from 0.621 to 0.517,
  and early-fusion ROC-AUC from 0.694 to 0.522. Reproduced the aggregate JSON
  byte for byte. Age-related variation matters in this cohort. The analysis
  does not isolate causal confounding or validate transfer.
- All 60 Python tests passed. Verified full-duration and interrupted Edge browser flows,
  MediaPipe model initialization, and the live loopback launch. Camera
  algorithm tests used synthetic observations. The hardware webcam remained
  off and physical camera accuracy was not measured.
- See [local session architecture](docs/architecture/LOCAL_SESSION_LAB.md)
  for launch, observation and synchronization details. Remaining integration
  requirements include camera/hardware validation, a prospective synchronized
  common endpoint, independent model and population validation, and any
  approved persistent storage. No real-time clinical or individual attention
  model was deployed.

## 13 December 2026 — Task 4 quality-guided reliability-aware fusion

Verified Task 3 was complete from its saved same-session comparison. Used
the same 58 original BALLADEER Attention Robots sessions, EPOC X at 128 Hz
and five seed-42 participant-stratified folds. Reused the original fold-fitted
EEG and gameplay logistic regression pipelines. There was no tuning,
calibration or synthetic research data. The existing model reports, cohort
audit and fold support were reproduced exactly.

EEG reliability equals the fraction of observed samples covered by usable
windows multiplied by mean channel support. For each channel, support is
the smallest selected spectral-feature window count divided by usable
windows. Gameplay weight is 1 for the verified complete gameplay summaries.
Fusion divides the weighted sum of the existing branch scores by the sum
of their weights. The threshold stays at 0.5. These technical weights and
uncalibrated scores were fixed without label-dependent fitting. The observed
normalized EEG weights were 0.468 to 0.497, with a median of 0.495.

| Model | Balanced accuracy (mean ± SD) | ROC-AUC (mean ± SD) |
| --- | ---: | ---: |
| Gameplay only | 0.667 ± 0.144 | 0.770 ± 0.050 |
| EEG only | 0.590 ± 0.151 | 0.621 ± 0.171 |
| Age only | 0.610 ± 0.098 | 0.792 ± 0.109 |
| EEG + gameplay, early fusion | 0.653 ± 0.139 | 0.694 ± 0.178 |
| Equal-weight late fusion | 0.643 ± 0.160 | 0.709 ± 0.134 |
| Quality-guided late fusion | 0.677 ± 0.148 | 0.709 ± 0.134 |
| EEG quality only | 0.503 ± 0.137 | 0.472 ± 0.239 |

Relative to equal weighting, the guided rule increased balanced accuracy
by 0.033 (conditional paired bootstrap 95% interval 0.000 to 0.067), with
unchanged ROC-AUC and specificity. The pooled confusion matrix changed from
[[19,10],[11,18]] to [[19,10],[9,20]]. Relative to gameplay alone, the
balanced-accuracy change was +0.010 (interval −0.110 to +0.120) and the
ROC-AUC change was −0.061 (interval −0.192 to +0.067). This experiment does
not show a consistent benefit over gameplay. The eligible cohort has narrow
quality variation. Availability is constant, so a mask-only model supplies
no additional comparison. Low-quality and missing-modality performance were
not evaluated. The paired intervals are conditional on these fitted folds.

The existing matched trainer now supports `--quality-guided`, with the
previous default preserved. The [aggregate report](docs/experiments/ROBOTS_QUALITY_FUSION_RESULTS.json)
includes all metrics, fold variability, confusion matrices and paired
contrasts. An independent rerun reproduced it byte for byte. The original game,
webcam and frontend modules and historical results were left untouched.
No individual outputs or trained bundles were added. Task 5 work was not
started or extended during this stage.
All 61 Python tests passed, including the new weighting regression test.

## 13 December 2026 — Task 5 virtual EEG hardware simulation

Reviewed the architecture, implementation plan, previous task results, Qraftnet
synthetic twin and NeuroFocus prototypes. Reused Qraftnet's BioAmp/ADC calculation
and the existing EEG quality, preprocessing, feature and inference interfaces.
Added a standalone acquisition adapter and CLI for synthetic signals, unchanged
BALLADEER replay, and hardware-altered BALLADEER replay. Implemented paced packet
delivery, reconnect, virtual gain/clipping, AC coupling, sampling and fault
injection. Maintained separate source and simulated clocks and explicit origin
tags. No game, webcam, frontend or research experiment outputs were changed.

An original 128 Hz release recording replayed all 40,048 samples with exact
sample, feature, support and QC parity. A hardware replay with gain 15,
seeded noise, electrode dropout and a lost packet achieved 97.16% technical
expected-sample coverage and 238 finite cells. Default gain under the same
fault settings saturated enough input to reject every window. Hardware and
synthetic modes withheld model inference. Lossless replay exercised the
completed-recording input contract. The optional private Phase 4.6 bundle
was unavailable for an actual scoring smoke test.

See the [virtual EEG architecture and demo](docs/architecture/VIRTUAL_EEG.md)
for configuration, execution and integration boundaries. This work supplies a
local software replacement for the planned hardware. Real-time coordination
can consume the emitted packet times and technical quality indicators. It
requires explicit session-clock anchors and must preserve provenance. The
simulation produced no research model performance measurements. Task 6
backend and database work awaits approval.
All 65 Python tests passed. The paced 16-second synthetic demo delivered 2,048 samples and produced 68 finite feature cells with inference withheld.

## 13 December 2026 — Task 6 local demo backend and database

Fetched and inspected `origin/main` at `79958fd`, the published game branch
at `4f4e5ba`, and the integration reference at `17d8fb1`, while remaining
on `ml-development`. The reference publishes a finalized Astro Rescue demo
summary and optional simulator and webcam handoffs. The team confirmed
production frontend selection, hosting, authentication, consent and retention
were open. Task 6 therefore implements the approved local demo scope only.

Added a loopback API and versioned SQLite archive for
`qraftnet-demo-session-v1`. It checks anonymous session IDs and provenance,
preserves relative game anchors and simulator software timing, and stores
aggregate gameplay and synthetic EEG QC and features as an immutable,
allowlisted derivative. Authenticated reads, idempotent writes and collision
handling are tested. The store keeps webcam availability without camera
observations, and excludes raw streams, historical replay, physical EEG,
participant data and model artifacts. Prediction, temporal assessment and
fusion remain explicitly unavailable under this demo contract. No game,
webcam, frontend or experimental result files were edited in this stage.

The Edge smoke test generated a completed session using the reference
branch's unchanged synthetic game and simulator, submitted it to the new
API, verified an idempotent retry, and read it back with 12 completed rounds,
38 anchors and synthetic EEG quality and features. Database and API tests
cover schema initialization and rejection, durability, concurrent retries,
conflicts, token checks, wrong-origin rejection, mismatched IDs, wrong source
tags, provisional EEG and privacy projection. See the
[backend handoff](docs/architecture/DEMO_ARCHIVE.md) for launch, contract and
examples.

### Consolidated handoff for the six assigned tasks

| Task | Delivered and verified |
| --- | --- |
| 1. EEG research model persistence and inference | Verified Phase 4.6 was already implemented. Preserved its provenance and quality gates and kept its private model artifact out of Git. The local bundle was unavailable for a fresh scoring run. |
| 2. Standalone behaviour | Evaluated 131 original Attention Robots participants with five shared participant folds and 12 historical block features. Gradient boosting reached 0.681 balanced accuracy. Logistic regression reached 0.752 ROC-AUC. Sensitivity analyses documented hits, maxBots and class weighting. |
| 3. Matched EEG and behaviour | Evaluated 58 eligible original same-session pairs. Gameplay alone scored 0.667 balanced accuracy and 0.770 ROC-AUC. Age alone reached 0.792 ROC-AUC. Both tested unweighted fusion baselines trailed gameplay on balanced accuracy and ROC-AUC. |
| 4. Reliability-aware fusion | Original-data quality weighting reached 0.677 balanced accuracy and 0.709 ROC-AUC. Compared with gameplay, the small balanced-accuracy gain had a paired interval spanning zero and ROC-AUC decreased. Existing folds and baselines reproduced. |
| 5. Virtual hardware | Implemented paced synthetic and recorded EEG replay, separate clocks, AC coupling, ADC, packet transport and faults. Lossless BALLADEER replay matched all 40,048 samples and direct feature/quality results. Synthetic and hardware-altered signals withheld inference. |
| 6. Demo backend | Implemented and tested the loopback archive, SQLite schema and reference frontend API compatibility using synthetic sessions. The canonical web integration and production study data store require team approval. |

The project still needs Vamshika and the team's decision on the canonical
frontend and same-origin relay, verified device/game/camera timing, a common
prospective temporal endpoint, and approved hosting, study access, consent,
withdrawal and retention policies. Historical BALLADEER features and models
remain scoped to compatible recorded data.
The final Python suite passed all 70 tests. Five archive-specific tests also passed after the final malformed-input check. The Git index was empty, and the two original experiment JSON checksums matched their earlier values.
