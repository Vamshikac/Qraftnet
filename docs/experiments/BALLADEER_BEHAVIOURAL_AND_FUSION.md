# BALLADEER behavioural baselines and quality-guided fusion

## Cohorts and evaluation

The endpoint is released definite assessment status, yes versus no, from BALLADEER. Recruitment group is separate. All 150 located Attention Robots desktop summaries passed the Phase 5.5 field and working-speed triplet checks. After excluding 19 undetermined assessments, the core cohort had 131 participants, 45 no and 86 yes. The feature vector contains four exported working-speed values, four omissions and four commissions in release order. The 73 participants with definite status and recorded hits had 15 no and 58 yes. The hit analysis keeps that subset separate and compares the same participants with and without the four hit fields. Ages were available for every evaluated participant. [Feature audit and cross-game limits](../research/BALLADEER_ASTRO_RESCUE_COMPATIBILITY.md)

The late-fusion evaluation joined one unambiguous gameplay summary and an EEG recording by participant, task and exact session folder. The supplied source files were read in place. The Phase 4 recording-only extractor produced 113 private archives, one for each definite same-session pair, with no extraction failures. Eighteen definite gameplay records had no eligible same-session EEG recording. Phase 4 feature schema, channel order, rate, units, reference, clock and preprocessing settings were checked before comparison. Each EEG vector contained 238 channel-ordered features. The two evaluated strata had no missing feature cells. EPOC Plus 256 Hz, with one no and two yes, was skipped for insufficient participant-separated class support. Files in different cohorts were kept separate. This join supports session-level comparison. Event-level timing and the alignment of EEG and individual game events remain unverified. [Session pairing and clock evidence](../research/BALLADEER_RESEARCH.md#verified-local-file-structure-and-pairing)

Each cohort uses deterministic five-fold participant-stratified cross-validation when class support permits, with seed 42. Comparators share the exact folds within a cohort. Prevalence uses the training-fold class fraction. Age-only and behavioural logistic regression reuse Phase 4's median imputation, standardization and logistic model with C=1. The forest uses 200 trees with two samples per leaf and square-root feature subsampling. In fusion, each behaviour branch uses core logistic regression. The EPOC X EEG branch uses the historical conditional forest candidate, and EPOC Plus uses logistic regression because the earlier EPOC Plus forests collapsed at the fixed threshold. This choice uses prior internal evidence on the same release. Transformations and fits use the training fold only. The fusion function receives held-out scores; it sees no assessment labels. No threshold search, recalibration, feature selection or class balancing was applied. No predictions or fitted models were written. [Prior EEG evaluation](EEG_MODEL_EVALUATION.md)

Scores greater than 0.5 are positive. Balanced accuracy is the mean of sensitivity and specificity. Brier score is the mean squared probability error. Tables use pooled held-out participant scores. Bracketed values are 95% class-stratified participant-bootstrap percentile intervals from 2,000 resamples of the fixed out-of-fold predictions. Paired differences use identical resampled participants for both models. These intervals do not include split or refit variability or adjust for multiple comparisons. The aggregate JSON also reports per-fold metrics, mean fold metrics, confusion matrices and intervals for balanced accuracy, sensitivity and specificity. Foldwise prevalence AUROC is 0.5. Its pooled AUROC can differ because training prevalence varies between folds.

## Phase 7.1 behavioural baselines

| Cohort and model | Balanced accuracy | AUROC [95%] | Sensitivity | Specificity | Brier |
| --- | ---: | --- | ---: | ---: | ---: |
| Core prevalence | .500 | .495 [.427, .574] | 1.000 | .000 | .226 |
| Core age only | .655 | .628 [.517, .738] | .977 | .333 | .211 |
| Core behavioural logistic | .634 | .743 [.652, .825] | .802 | .467 | .191 |
| Core behavioural forest | .665 | .729 [.630, .820] | .907 | .422 | .186 |
| Hit subset prevalence | .500 | .490 [.340, .625] | 1.000 | .000 | .163 |
| Hit subset age only | .500 | .267 [.138, .417] | 1.000 | .000 | .175 |
| Hit subset core logistic | .483 | .666 [.539, .791] | .966 | .000 | .164 |
| Hit subset core forest | .474 | .582 [.431, .717] | .948 | .000 | .173 |
| Hit subset hits-only logistic | .491 | .386 [.229, .557] | .983 | .000 | .180 |
| Hit subset core plus hits logistic | .483 | .654 [.524, .784] | .966 | .000 | .168 |

On the core cohort, behavioural logistic improved pooled AUROC over age-only by .115 [.030, .201]. Its Brier difference was −.020 [−.042, .003]. The forest improved AUROC by .101 [.013, .192] and Brier by −.025 [−.046, −.003]. These are internal comparisons. The logistic model's balanced accuracy was lower than the age comparator at the fixed threshold. In the hit subset, adding hits yielded AUROC difference −.011 [−.037, .009] and Brier difference +.004 [.001, .008] versus core logistic. All models had zero specificity on that subset at 0.5. Hit availability is label-associated in the release, and the subset cannot establish the incremental value of hits for the full cohort.

## Phase 7.2 late fusion

Let $p_B$ and $p_E$ be held-out behaviour and EEG probabilities. Let $q$ be the Phase 4 fraction of observed EEG samples belonging to usable windows, counting overlapping windows once. Let $a_B$ mark availability of the verified summary, and let $a_E$ mark availability of a compatible EEG score with $q > 0$.

$$
 p_{\mathrm{fusion}} = \frac{r_B p_B+r_E p_E}{r_B+r_E},\qquad
 (r_B,r_E) =
 \begin{cases}
 (a_B,a_E) & \text{equal weight} \\
 (a_B,a_E q) & \text{quality guided.}
 \end{cases}
$$

Unavailable scores have zero weight. When exactly one branch remains, this research implementation returns its score. When both are unavailable, it withholds. Behavioural quality represents export validity and availability. Errors and working speed are outcome-related measurements and do not set reliability weights. The weights were fixed before evaluation and have no fitted parameters. Coverage measures technical usability. It is not a calibrated probability of model correctness.

| Stratum and model | Balanced accuracy | AUROC [95%] | Sensitivity | Specificity | Brier |
| --- | ---: | --- | ---: | ---: | ---: |
| EPOC X 128 Hz, prevalence | .473 | .473 [.373, .575] | .774 | .172 | .250 |
| EPOC X, age only | .633 | .760 [.628, .882] | .645 | .621 | .202 |
| EPOC X, behaviour only | .619 | .677 [.537, .808] | .548 | .690 | .258 |
| EPOC X, EEG only | .715 | .761 [.620, .882] | .774 | .655 | .198 |
| EPOC X, equal weight | .719 | .768 [.633, .877] | .645 | .793 | .203 |
| EPOC X, quality guided | .719 | .766 [.631, .877] | .645 | .793 | .203 |
| EPOC Plus 128 Hz, prevalence | .500 | .411 [.250, .575] | 1.000 | .000 | .136 |
| EPOC Plus, age only | .500 | .497 [.263, .729] | 1.000 | .000 | .137 |
| EPOC Plus, behaviour only | .488 | .655 [.476, .818] | .976 | .000 | .135 |
| EPOC Plus, EEG only | .565 | .512 [.307, .726] | .881 | .250 | .195 |
| EPOC Plus, equal weight | .527 | .580 [.372, .780] | .929 | .125 | .145 |
| EPOC Plus, quality guided | .527 | .580 [.372, .780] | .929 | .125 | .144 |

The EPOC X cohort contained 29 no and 31 yes. Quality-guided fusion improved AUROC over behaviour-only by .089 [.012, .172] and Brier by −.055 [−.092, −.018]. AUROC differences versus age-only and EEG-only were .007 [−.108, .122] and .006 [−.096, .114]. The comparison with equal weighting was −.0011 [−.0067, .0000], with nearly identical Brier scores. Mean fold AUROC was .770 for quality-guided, .776 for equal-weight and .798 for age-only. The available results leave benefit over stronger comparators unestablished.

The EPOC Plus cohort contained 8 no and 42 yes. Quality-guided fusion fell below behaviour-only on the AUROC point estimate, with difference −.074 [−.191, .054]. The same comparison gave Brier difference +.009 [−.019, .039]. Relative to equal weighting, quality guidance had AUROC difference .000 [−.012, .015] and Brier difference −.00038 [−.00099, .00011]. It improved Brier over EEG-only by −.051 [−.098, −.012]. No consistent advantage over the best unimodal branch emerged across the two cohorts. Median EEG coverage was about .984 in each stratum, with two participants below .90 in each. Mean normalized EEG weight was about .492 in both. This high coverage and limited low-quality support constrain the test of reliability weighting.

### Availability and quality stress tests

The tests modify only the availability flags and coverage attached to real held-out scores. They do not create or substitute EEG samples. Removing EEG returns the behaviour-only score. Removing the gameplay summary returns the EEG-only score. Zero EEG coverage drops its weight. Removing both streams withheld all outputs in both cohorts. Capping EEG coverage at .25 reduced its normalized weight from .50 with equal weighting to .20 with quality guidance. Under that perturbation, EPOC Plus Brier was .134 with quality guidance and .145 with equal weighting, while EPOC X Brier rose to .230 from .203. These stress tests verify the weighting and abstention rules. The paired cohort cannot establish performance for naturally missing or corrupted streams.

## Reproduction and integration

Pass the extracted release directory in `BALLADEER_DATASET_DIR`. The first command produces private Phase 4 recording archives under a directory outside Git and prints the new directory name. Use that name as `$privateFeatureRun`. The second command emits aggregate results.

```powershell
$privateParent = Join-Path $env:LOCALAPPDATA 'Qraftnet-private'
& .\.venv\Scripts\python.exe -B scripts/evaluate_balladeer_multimodal.py --phase prepare-eeg --dataset $env:BALLADEER_DATASET_DIR --private-output $privateParent --workers 4
& .\.venv\Scripts\python.exe -B scripts/evaluate_balladeer_multimodal.py --phase all --dataset $env:BALLADEER_DATASET_DIR --feature-dir $privateFeatureRun
```

Use `--phase behaviour` for a gameplay-only run without EEG archives. The reusable `qraftnet.evaluation.multimodal.fuse_probabilities` accepts optional branch probabilities, EEG coverage and declared origins. It returns a pooled probability, normalized weights and a reason when withholding. Use it only with verified matched-session scores targeting the same assessment outcome. The accepted research origins are `balladeer_robots_summary` and `balladeer_robots_recording`. Astro Rescue and synthetic EEG origins are rejected. The helper does not load a model or estimate individual uncertainty. These results are retrospective within one release. They do not establish a clinical endpoint, generalization to Indian children, a transferable model, temporal attention-state prediction or external clock alignment. A live integration needs paired external validation, consented acquisition and independently justified eligibility and calibration.
