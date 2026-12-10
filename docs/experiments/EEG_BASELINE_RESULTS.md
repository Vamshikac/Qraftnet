# BALLADEER EEG baseline models

## Target and cohort

The target is the released participant-level assessment field `diagnosed`: definite `yes` (positive) versus definite `no` (negative). `Undetermined` is excluded from supervised training and evaluation. Recruitment (ADHD referral vs comparison) is a separate cohort descriptor. Comparison recruits can have a positive released assessment. Neither recruitment nor the assessment status labels a moment of attention. The study is retrospective and restricted to the BALLADEER release. [BALLADEER cohort and labels](../research/BALLADEER_RESEARCH.md) · [Validation strategy](../architecture/VALIDATION_STRATEGY.md)

Use the Phase 4.3 per-recording channel-feature medians with at least three valid windows per cell. Analyze each recording condition, exact device model, native sampling rate and ordered electrode layout as its own stratum. Preserve all columns, including incomplete ones. The main EEG models use only EEG feature cells. Age-only logistic regression is an explicit metadata comparator. Within each stratum inspect class prevalence, age and recruitment composition. Device and task differences are assessed descriptively because acquisition and task are coupled and participant availability differs. These comparisons cannot identify a causal device or task effect. [Feature extraction](../architecture/EEG_FEATURE_EXTRACTION.md)

## Evaluation

Stratify one row per unique participant with shuffled StratifiedKFold and seed 42, then assign every recording of that participant to the same fold. Use five folds or the smaller definite class participant count, whichever is lower. Skip cohorts with fewer than two participants in either class. Reuse identical indices for all models in each stratum. An evaluation run assigns each participant to one held-out fold per stratum. Participants can recur across separate strata. Results are within-stratum estimates and are not independent external validations.

| Model | Fixed settings |
| --- | --- |
| Majority | Most frequent training-recording class. Class ties yield negative. |
| Logistic | L2, C=1, LBFGS, maximum 2,000 iterations. |
| SVM | RBF kernel, C=1, gamma=scale, decision margin used for ranking. |
| Random forest | 200 trees, sqrt feature sampling, minimum leaf size 2, seed 42. |
| Age-only comparator | Same logistic pipeline applied only to age in years. |

All non-dummy pipelines fit median imputation solely to training rows. A column completely missing in training receives a zero fill for missing values by the configured imputer. Scale only logistic and SVM inputs using training-fold means and variances. Use no feature selection, resampling, class weighting, calibration or hyperparameter search. Use >0.5 as the positive threshold for probability outputs and >0 for the SVM margin. Score ties are negative. Precision is assigned zero when the model predicts no positives.

Report accuracy, balanced accuracy, precision, recall, specificity, F1, and AUROC per held-out fold, followed by the arithmetic mean and sample standard deviation. Confusion matrices are ordered `[[TN, FP], [FN, TP]]`. The pooled confusion matrix sums held-out predictions. Pooled AUROC compares out-of-fold scores despite possible cross-fold shifts, so fold-level AUROC is preferred for model comparison. Participant metrics average that person's held-out scores before applying the same threshold. If a stratum has one recording per participant, both levels coincide. No best model was selected for deployment. [scikit-learn imputation](https://scikit-learn.org/1.6/modules/generated/sklearn.impute.SimpleImputer.html) · [Validation strategy](../architecture/VALIDATION_STRATEGY.md)

## Reproduce locally

Use the existing Python 3.12 virtual environment. Set `BALLADEER_DATASET_DIR` to the extracted release outside Git. Choose a private writable directory outside the dataset and repository. Each export creates a new `qraftnet-eeg-*` directory. Set `$run` to that run directory before auditing or evaluating.

~~~powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements/eeg-models.txt
$private = Join-Path $env:LOCALAPPDATA 'QRAFT-Net\Phase44'
& .\.venv\Scripts\python.exe -B scripts/extract_balladeer_eeg_features.py --output-dir $private --recording-only --workers 5
$run = & .\.venv\Scripts\python.exe -B -c "from pathlib import Path; import sys; print(max(Path(sys.argv[1]).glob('qraftnet-eeg-*'), key=lambda p:p.stat().st_mtime))" $private
& .\.venv\Scripts\python.exe -B scripts/train_balladeer_eeg_baselines.py --feature-dir $run --audit-only
& .\.venv\Scripts\python.exe -B scripts/train_balladeer_eeg_baselines.py --feature-dir $run
~~~

The Python lookup also works with Windows Store application-data redirection. The recording-only export writes summaries, source grouping keys, QC, and feature support counts outside Git. It omits raw samples, feature windows and labels. Treat the archives as private participant-level data. The model command reads those archives and the release's demographics locally and emits aggregate counts and metrics. It writes no predictions or model artifacts. The environment uses scikit-learn 1.6.1, joblib 1.4.2, threadpoolctl 3.6.0, NumPy 2.2.6 and SciPy 1.15.3.

## Pretraining cohort audit

The private recording-only run produced 677 summaries from 683 EEG files with zero export errors. Six Slackline recordings had zero usable windows. The archived cohort contained 156 unique participants, including 86 definite yes, 50 definite no and 20 undetermined. Removing 80 undetermined recording summaries left 597 eligible recordings from 136 unique participants. Seven strata contributed 591 evaluated recordings from the same 136 participants. Both 256 Hz strata were ineligible for grouped CV because each had only one negative participant.

| Condition / device / rate | Participants / rows | No / Yes | Excluded undetermined rows | Features | Missing cells / rows | Age no mean ? SD | Age yes mean ? SD | CV folds |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | 50 / 50 | 8 / 42 | 5 | 238 | 0 / 0 | 10.25 ? 3.54 | 11.48 ? 2.74 | 5 |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 256 Hz | 3 / 3 | 1 / 2 | 1 | 238 | 0 / 0 | 17.00 (one) | 11.00 ? 2.83 | 0 |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | 62 / 62 | 31 / 31 | 11 | 238 | 0 / 0 | 15.29 ? 3.69 | 11.45 ? 3.16 | 5 |
| Cognifit / Emotiv EPOC Plus / 128 Hz | 50 / 50 | 8 / 42 | 6 | 238 | 0 / 0 | 10.62 ? 3.16 | 11.40 ? 2.71 | 5 |
| Cognifit / Emotiv EPOC Plus / 256 Hz | 3 / 3 | 1 / 2 | 0 | 238 | 0 / 0 | 17.00 (one) | 11.00 ? 2.83 | 0 |
| Cognifit / Emotiv EPOC X / 128 Hz | 62 / 62 | 31 / 31 | 10 | 238 | 0 / 0 | 15.84 ? 3.38 | 11.77 ? 3.35 | 5 |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | 123 / 123 | 43 / 80 | 16 | 493 | 510 / 22 | 13.37 ? 4.38 | 11.47 ? 2.98 | 5 |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | 122 / 122 | 44 / 78 | 16 | 493 | 901 / 38 | 13.75 ? 4.28 | 11.49 ? 2.96 | 5 |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | 122 / 122 | 44 / 78 | 15 | 493 | 646 / 31 | 13.75 ? 4.28 | 11.36 ? 2.94 | 5 |

The audit found 2,057 missing feature cells across 91 eligible recording rows, all in CGX. All eligible 128 Hz and 256 Hz Emotiv summary cells were finite. Age was present for every evaluated record. Within strata, each participant had one recording, so recording and participant metrics are numerically identical. Participant counts across strata overlap.

## Cross-validation results

Each row gives fold mean ? sample SD. The last column pools held-out confusion counts as TN/FP/FN/TP. All four EEG baselines and the age comparator are shown for each evaluated cohort.

| Condition / device / rate | Model | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | Pooled confusion |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | Majority | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.500 ? 0.000 | 0/8/0/42 |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | Logistic | 0.780 ? 0.110 | 0.592 ? 0.187 | 0.869 ? 0.094 | 0.883 ? 0.136 | 0.300 ? 0.447 | 0.867 ? 0.071 | 0.535 ? 0.258 | 2/6/5/37 |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | SVM | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.551 ? 0.277 | 0/8/0/42 |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | Random forest | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.604 ? 0.263 | 0/8/0/42 |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | Age only | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.699 ? 0.311 | 0/8/0/42 |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | Majority | 0.485 ? 0.021 | 0.500 ? 0.000 | 0.092 ? 0.206 | 0.200 ? 0.447 | 0.800 ? 0.447 | 0.126 ? 0.282 | 0.500 ? 0.000 | 24/7/25/6 |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | Logistic | 0.562 ? 0.131 | 0.562 ? 0.128 | 0.547 ? 0.122 | 0.638 ? 0.223 | 0.486 ? 0.170 | 0.580 ? 0.160 | 0.620 ? 0.125 | 15/16/11/20 |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | SVM | 0.562 ? 0.199 | 0.564 ? 0.197 | 0.567 ? 0.190 | 0.557 ? 0.237 | 0.571 ? 0.231 | 0.554 ? 0.210 | 0.684 ? 0.190 | 18/13/14/17 |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | Random forest | 0.821 ? 0.073 | 0.817 ? 0.070 | 0.799 ? 0.123 | 0.900 ? 0.149 | 0.733 ? 0.190 | 0.834 ? 0.071 | 0.805 ? 0.154 | 23/8/3/28 |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | Age only | 0.642 ? 0.104 | 0.643 ? 0.105 | 0.633 ? 0.095 | 0.643 ? 0.186 | 0.643 ? 0.082 | 0.633 ? 0.142 | 0.803 ? 0.079 | 20/11/11/20 |
| Cognifit / Emotiv EPOC Plus / 128 Hz | Majority | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.500 ? 0.000 | 0/8/0/42 |
| Cognifit / Emotiv EPOC Plus / 128 Hz | Logistic | 0.740 ? 0.152 | 0.438 ? 0.062 | 0.816 ? 0.078 | 0.875 ? 0.125 | 0.000 ? 0.000 | 0.844 ? 0.099 | 0.457 ? 0.313 | 0/8/5/37 |
| Cognifit / Emotiv EPOC Plus / 128 Hz | SVM | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.481 ? 0.333 | 0/8/0/42 |
| Cognifit / Emotiv EPOC Plus / 128 Hz | Random forest | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.510 ? 0.162 | 0/8/0/42 |
| Cognifit / Emotiv EPOC Plus / 128 Hz | Age only | 0.840 ? 0.055 | 0.500 ? 0.000 | 0.840 ? 0.055 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.912 ? 0.032 | 0.357 ? 0.249 | 0/8/0/42 |
| Cognifit / Emotiv EPOC X / 128 Hz | Majority | 0.485 ? 0.021 | 0.500 ? 0.000 | 0.092 ? 0.206 | 0.200 ? 0.447 | 0.800 ? 0.447 | 0.126 ? 0.282 | 0.500 ? 0.000 | 24/7/25/6 |
| Cognifit / Emotiv EPOC X / 128 Hz | Logistic | 0.532 ? 0.105 | 0.533 ? 0.102 | 0.533 ? 0.103 | 0.457 ? 0.152 | 0.610 ? 0.102 | 0.488 ? 0.129 | 0.543 ? 0.112 | 19/12/17/14 |
| Cognifit / Emotiv EPOC X / 128 Hz | SVM | 0.627 ? 0.081 | 0.621 ? 0.073 | 0.674 ? 0.184 | 0.610 ? 0.102 | 0.633 ? 0.217 | 0.622 ? 0.050 | 0.681 ? 0.116 | 20/11/12/19 |
| Cognifit / Emotiv EPOC X / 128 Hz | Random forest | 0.663 ? 0.170 | 0.660 ? 0.166 | 0.733 ? 0.253 | 0.652 ? 0.221 | 0.667 ? 0.312 | 0.660 ? 0.147 | 0.722 ? 0.213 | 21/10/11/20 |
| Cognifit / Emotiv EPOC X / 128 Hz | Age only | 0.694 ? 0.141 | 0.700 ? 0.139 | 0.687 ? 0.064 | 0.690 ? 0.313 | 0.710 ? 0.072 | 0.665 ? 0.199 | 0.826 ? 0.040 | 22/9/10/21 |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | Majority | 0.651 ? 0.015 | 0.500 ? 0.000 | 0.651 ? 0.015 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.788 ? 0.011 | 0.500 ? 0.000 | 0/43/0/80 |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | Logistic | 0.619 ? 0.075 | 0.578 ? 0.082 | 0.704 ? 0.063 | 0.713 ? 0.056 | 0.444 ? 0.112 | 0.708 ? 0.059 | 0.602 ? 0.103 | 19/24/23/57 |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | SVM | 0.683 ? 0.041 | 0.553 ? 0.064 | 0.678 ? 0.042 | 0.988 ? 0.028 | 0.119 ? 0.153 | 0.803 ? 0.019 | 0.668 ? 0.046 | 5/38/1/79 |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | Random forest | 0.684 ? 0.069 | 0.597 ? 0.072 | 0.705 ? 0.050 | 0.887 ? 0.093 | 0.306 ? 0.142 | 0.784 ? 0.054 | 0.660 ? 0.080 | 13/30/9/71 |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | Age only | 0.765 ? 0.075 | 0.681 ? 0.090 | 0.751 ? 0.059 | 0.963 ? 0.034 | 0.400 ? 0.164 | 0.843 ? 0.046 | 0.628 ? 0.098 | 17/26/3/77 |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | Majority | 0.639 ? 0.017 | 0.500 ? 0.000 | 0.639 ? 0.017 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.780 ? 0.013 | 0.500 ? 0.000 | 0/44/0/78 |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | Logistic | 0.549 ? 0.116 | 0.511 ? 0.138 | 0.653 ? 0.109 | 0.653 ? 0.099 | 0.369 ? 0.257 | 0.649 ? 0.088 | 0.564 ? 0.157 | 16/28/27/51 |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | SVM | 0.639 ? 0.064 | 0.530 ? 0.051 | 0.654 ? 0.042 | 0.922 ? 0.073 | 0.139 ? 0.062 | 0.765 ? 0.049 | 0.637 ? 0.133 | 6/38/6/72 |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | Random forest | 0.696 ? 0.122 | 0.622 ? 0.144 | 0.713 ? 0.100 | 0.897 ? 0.060 | 0.347 ? 0.253 | 0.792 ? 0.077 | 0.646 ? 0.169 | 15/29/8/70 |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | Age only | 0.753 ? 0.074 | 0.695 ? 0.091 | 0.760 ? 0.069 | 0.912 ? 0.095 | 0.478 ? 0.199 | 0.825 ? 0.051 | 0.664 ? 0.088 | 21/23/7/71 |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | Majority | 0.639 ? 0.017 | 0.500 ? 0.000 | 0.639 ? 0.017 | 1.000 ? 0.000 | 0.000 ? 0.000 | 0.780 ? 0.013 | 0.500 ? 0.000 | 0/44/0/78 |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | Logistic | 0.613 ? 0.160 | 0.566 ? 0.156 | 0.676 ? 0.123 | 0.740 ? 0.173 | 0.392 ? 0.171 | 0.705 ? 0.141 | 0.584 ? 0.132 | 17/27/20/58 |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | SVM | 0.606 ? 0.114 | 0.499 ? 0.092 | 0.634 ? 0.068 | 0.882 ? 0.160 | 0.117 ? 0.089 | 0.736 ? 0.101 | 0.668 ? 0.157 | 5/39/9/69 |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | Random forest | 0.687 ? 0.091 | 0.624 ? 0.098 | 0.714 ? 0.069 | 0.858 ? 0.083 | 0.389 ? 0.157 | 0.778 ? 0.064 | 0.696 ? 0.120 | 17/27/11/67 |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | Age only | 0.745 ? 0.058 | 0.688 ? 0.083 | 0.758 ? 0.071 | 0.898 ? 0.057 | 0.478 ? 0.199 | 0.819 ? 0.035 | 0.672 ? 0.080 | 21/23/8/70 |

## Confounding and limitations

- In Robots at 128 Hz, EPOC X and EPOC Plus had different class balance (31/31 versus 8/42 negative/positive). The same contrast occurred in CogniFit. The Plus majority model achieved 0.840 accuracy and 0.500 balanced accuracy in both tasks. Its random forest also predicted every held-out record positive at the fixed threshold. Device-stratum performance differences combine cohort composition, acquisition differences, and small negative counts.
- The Robots EPOC X random forest achieved mean balanced accuracy 0.817 and AUROC 0.805. Age alone reached AUROC 0.803 on the same folds. In CogniFit EPOC X, age alone reached AUROC 0.826 versus 0.722 for the strongest EEG model by mean AUROC. Age alone also had higher balanced accuracy than every EEG model in each Slackline level. These comparisons show that age is informative in this cohort and justify assessing its influence before attributing differences to EEG.
- CogniFit EPOC Plus logistic regression produced mean balanced accuracy 0.438 and AUROC 0.457. The SVM and forest reached 0.500 balanced accuracy there despite apparently high raw accuracy. Results varied by model, task and device. Slackline levels share participants, so their scores are correlated.
- These are fixed internal research baselines without an independent test cohort or model selection. Fold SD describes observed fold variation and is not a confidence interval. Released assessment status is a participant-level endpoint. Clinical inference, temporal attention inference and transfer to Indian children require different evidence. Phase 4.3's offline filtering also limits prospective use.

## Fold-level verification

Each block reports the shared test class counts, then every model's seven metrics and confusion counts by fold. The aggregate results were generated from the private feature-table run. All 38 synthetic tests passed and the real-data evaluation completed without model-fit errors.

<details><summary>AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz</summary>

| Fold | Train participants | Test participants | Test no / yes |
| ---: | ---: | ---: | ---: |
| 1 | 40 | 10 | 1 / 9 |
| 2 | 40 | 10 | 1 / 9 |
| 3 | 40 | 10 | 2 / 8 |
| 4 | 40 | 10 | 2 / 8 |
| 5 | 40 | 10 | 2 / 8 |

| Model | Fold | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | TN/FP/FN/TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Majority | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.500 | 0/1/0/9 |
| Majority | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.500 | 0/1/0/9 |
| Majority | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| Majority | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| Majority | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| Logistic | 1 | 0.700 | 0.833 | 1.000 | 0.667 | 1.000 | 0.800 | 0.889 | 1/0/3/6 |
| Logistic | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.222 | 0/1/0/9 |
| Logistic | 3 | 0.700 | 0.438 | 0.778 | 0.875 | 0.000 | 0.824 | 0.438 | 0/2/1/7 |
| Logistic | 4 | 0.900 | 0.750 | 0.889 | 1.000 | 0.500 | 0.941 | 0.688 | 1/1/0/8 |
| Logistic | 5 | 0.700 | 0.438 | 0.778 | 0.875 | 0.000 | 0.824 | 0.438 | 0/2/1/7 |
| SVM | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 1.000 | 0/1/0/9 |
| SVM | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.444 | 0/1/0/9 |
| SVM | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.562 | 0/2/0/8 |
| SVM | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| SVM | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.250 | 0/2/0/8 |
| Random forest | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.889 | 0/1/0/9 |
| Random forest | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.444 | 0/1/0/9 |
| Random forest | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.875 | 0/2/0/8 |
| Random forest | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| Random forest | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.312 | 0/2/0/8 |
| Age only | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 1.000 | 0/1/0/9 |
| Age only | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.278 | 0/1/0/9 |
| Age only | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.531 | 0/2/0/8 |
| Age only | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 1.000 | 0/2/0/8 |
| Age only | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.688 | 0/2/0/8 |

</details>

<details><summary>AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz</summary>

| Fold | Train participants | Test participants | Test no / yes |
| ---: | ---: | ---: | ---: |
| 1 | 49 | 13 | 7 / 6 |
| 2 | 49 | 13 | 6 / 7 |
| 3 | 50 | 12 | 6 / 6 |
| 4 | 50 | 12 | 6 / 6 |
| 5 | 50 | 12 | 6 / 6 |

| Model | Fold | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | TN/FP/FN/TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Majority | 1 | 0.462 | 0.500 | 0.462 | 1.000 | 0.000 | 0.632 | 0.500 | 0/7/0/6 |
| Majority | 2 | 0.462 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/7/0 |
| Majority | 3 | 0.500 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/6/0 |
| Majority | 4 | 0.500 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/6/0 |
| Majority | 5 | 0.500 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/6/0 |
| Logistic | 1 | 0.538 | 0.548 | 0.500 | 0.667 | 0.429 | 0.571 | 0.619 | 3/4/2/4 |
| Logistic | 2 | 0.769 | 0.762 | 0.750 | 0.857 | 0.667 | 0.800 | 0.619 | 4/2/1/6 |
| Logistic | 3 | 0.500 | 0.500 | 0.500 | 0.333 | 0.667 | 0.400 | 0.722 | 4/2/4/2 |
| Logistic | 4 | 0.583 | 0.583 | 0.556 | 0.833 | 0.333 | 0.667 | 0.722 | 2/4/1/5 |
| Logistic | 5 | 0.417 | 0.417 | 0.429 | 0.500 | 0.333 | 0.462 | 0.417 | 2/4/3/3 |
| SVM | 1 | 0.846 | 0.845 | 0.833 | 0.833 | 0.857 | 0.833 | 0.952 | 6/1/1/5 |
| SVM | 2 | 0.462 | 0.476 | 0.500 | 0.286 | 0.667 | 0.364 | 0.690 | 4/2/5/2 |
| SVM | 3 | 0.500 | 0.500 | 0.500 | 0.667 | 0.333 | 0.571 | 0.694 | 2/4/2/4 |
| SVM | 4 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 | 0.333 | 0.417 | 2/4/4/2 |
| SVM | 5 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 4/2/2/4 |
| Random forest | 1 | 0.923 | 0.917 | 1.000 | 0.833 | 1.000 | 0.909 | 0.952 | 7/0/1/5 |
| Random forest | 2 | 0.846 | 0.833 | 0.778 | 1.000 | 0.667 | 0.875 | 0.738 | 4/2/0/7 |
| Random forest | 3 | 0.750 | 0.750 | 0.800 | 0.667 | 0.833 | 0.727 | 0.944 | 5/1/2/4 |
| Random forest | 4 | 0.750 | 0.750 | 0.667 | 1.000 | 0.500 | 0.800 | 0.583 | 3/3/0/6 |
| Random forest | 5 | 0.833 | 0.833 | 0.750 | 1.000 | 0.667 | 0.857 | 0.806 | 4/2/0/6 |
| Age only | 1 | 0.769 | 0.774 | 0.714 | 0.833 | 0.714 | 0.769 | 0.929 | 5/2/1/5 |
| Age only | 2 | 0.692 | 0.690 | 0.714 | 0.714 | 0.667 | 0.714 | 0.810 | 4/2/2/5 |
| Age only | 3 | 0.500 | 0.500 | 0.500 | 0.333 | 0.667 | 0.400 | 0.750 | 4/2/4/2 |
| Age only | 4 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.806 | 4/2/2/4 |
| Age only | 5 | 0.583 | 0.583 | 0.571 | 0.667 | 0.500 | 0.615 | 0.722 | 3/3/2/4 |

</details>

<details><summary>Cognifit / Emotiv EPOC Plus / 128 Hz</summary>

| Fold | Train participants | Test participants | Test no / yes |
| ---: | ---: | ---: | ---: |
| 1 | 40 | 10 | 1 / 9 |
| 2 | 40 | 10 | 1 / 9 |
| 3 | 40 | 10 | 2 / 8 |
| 4 | 40 | 10 | 2 / 8 |
| 5 | 40 | 10 | 2 / 8 |

| Model | Fold | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | TN/FP/FN/TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Majority | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.500 | 0/1/0/9 |
| Majority | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.500 | 0/1/0/9 |
| Majority | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| Majority | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| Majority | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.500 | 0/2/0/8 |
| Logistic | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.222 | 0/1/0/9 |
| Logistic | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 1.000 | 0/1/0/9 |
| Logistic | 3 | 0.700 | 0.438 | 0.778 | 0.875 | 0.000 | 0.824 | 0.438 | 0/2/1/7 |
| Logistic | 4 | 0.600 | 0.375 | 0.750 | 0.750 | 0.000 | 0.750 | 0.312 | 0/2/2/6 |
| Logistic | 5 | 0.600 | 0.375 | 0.750 | 0.750 | 0.000 | 0.750 | 0.312 | 0/2/2/6 |
| SVM | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.000 | 0/1/0/9 |
| SVM | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.778 | 0/1/0/9 |
| SVM | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.375 | 0/2/0/8 |
| SVM | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.438 | 0/2/0/8 |
| SVM | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.812 | 0/2/0/8 |
| Random forest | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.444 | 0/1/0/9 |
| Random forest | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.667 | 0/1/0/9 |
| Random forest | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.312 | 0/2/0/8 |
| Random forest | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.688 | 0/2/0/8 |
| Random forest | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.438 | 0/2/0/8 |
| Age only | 1 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.167 | 0/1/0/9 |
| Age only | 2 | 0.900 | 0.500 | 0.900 | 1.000 | 0.000 | 0.947 | 0.056 | 0/1/0/9 |
| Age only | 3 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.656 | 0/2/0/8 |
| Age only | 4 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.375 | 0/2/0/8 |
| Age only | 5 | 0.800 | 0.500 | 0.800 | 1.000 | 0.000 | 0.889 | 0.531 | 0/2/0/8 |

</details>

<details><summary>Cognifit / Emotiv EPOC X / 128 Hz</summary>

| Fold | Train participants | Test participants | Test no / yes |
| ---: | ---: | ---: | ---: |
| 1 | 49 | 13 | 6 / 7 |
| 2 | 49 | 13 | 7 / 6 |
| 3 | 50 | 12 | 6 / 6 |
| 4 | 50 | 12 | 6 / 6 |
| 5 | 50 | 12 | 6 / 6 |

| Model | Fold | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | TN/FP/FN/TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Majority | 1 | 0.462 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/7/0 |
| Majority | 2 | 0.462 | 0.500 | 0.462 | 1.000 | 0.000 | 0.632 | 0.500 | 0/7/0/6 |
| Majority | 3 | 0.500 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/6/0 |
| Majority | 4 | 0.500 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/6/0 |
| Majority | 5 | 0.500 | 0.500 | 0.000 | 0.000 | 1.000 | 0.000 | 0.500 | 6/0/6/0 |
| Logistic | 1 | 0.462 | 0.476 | 0.500 | 0.286 | 0.667 | 0.364 | 0.548 | 4/2/5/2 |
| Logistic | 2 | 0.615 | 0.607 | 0.600 | 0.500 | 0.714 | 0.545 | 0.500 | 5/2/3/3 |
| Logistic | 3 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.694 | 4/2/2/4 |
| Logistic | 4 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 | 0.583 | 3/3/3/3 |
| Logistic | 5 | 0.417 | 0.417 | 0.400 | 0.333 | 0.500 | 0.364 | 0.389 | 3/3/4/2 |
| SVM | 1 | 0.615 | 0.607 | 0.625 | 0.714 | 0.500 | 0.667 | 0.595 | 3/3/2/5 |
| SVM | 2 | 0.769 | 0.750 | 1.000 | 0.500 | 1.000 | 0.667 | 0.810 | 7/0/3/3 |
| SVM | 3 | 0.583 | 0.583 | 0.571 | 0.667 | 0.500 | 0.615 | 0.722 | 3/3/2/4 |
| SVM | 4 | 0.583 | 0.583 | 0.571 | 0.667 | 0.500 | 0.615 | 0.750 | 3/3/2/4 |
| SVM | 5 | 0.583 | 0.583 | 0.600 | 0.500 | 0.667 | 0.545 | 0.528 | 4/2/3/3 |
| Random forest | 1 | 0.462 | 0.464 | 0.500 | 0.429 | 0.500 | 0.462 | 0.548 | 3/3/4/3 |
| Random forest | 2 | 0.769 | 0.750 | 1.000 | 0.500 | 1.000 | 0.667 | 0.786 | 7/0/3/3 |
| Random forest | 3 | 0.750 | 0.750 | 0.667 | 1.000 | 0.500 | 0.800 | 0.806 | 3/3/0/6 |
| Random forest | 4 | 0.833 | 0.833 | 1.000 | 0.667 | 1.000 | 0.800 | 1.000 | 6/0/2/4 |
| Random forest | 5 | 0.500 | 0.500 | 0.500 | 0.667 | 0.333 | 0.571 | 0.472 | 2/4/2/4 |
| Age only | 1 | 0.538 | 0.560 | 0.667 | 0.286 | 0.833 | 0.400 | 0.869 | 5/1/5/2 |
| Age only | 2 | 0.846 | 0.857 | 0.750 | 1.000 | 0.714 | 0.857 | 0.857 | 5/2/0/6 |
| Age only | 3 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.667 | 0.792 | 4/2/2/4 |
| Age only | 4 | 0.583 | 0.583 | 0.600 | 0.500 | 0.667 | 0.545 | 0.833 | 4/2/3/3 |
| Age only | 5 | 0.833 | 0.833 | 0.750 | 1.000 | 0.667 | 0.857 | 0.778 | 4/2/0/6 |

</details>

<details><summary>SlacklineLvl1 / CGX Quick-32r / 500 Hz</summary>

| Fold | Train participants | Test participants | Test no / yes |
| ---: | ---: | ---: | ---: |
| 1 | 98 | 25 | 9 / 16 |
| 2 | 98 | 25 | 9 / 16 |
| 3 | 98 | 25 | 9 / 16 |
| 4 | 99 | 24 | 8 / 16 |
| 5 | 99 | 24 | 8 / 16 |

| Model | Fold | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | TN/FP/FN/TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Majority | 1 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.500 | 0/9/0/16 |
| Majority | 2 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.500 | 0/9/0/16 |
| Majority | 3 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.500 | 0/9/0/16 |
| Majority | 4 | 0.667 | 0.500 | 0.667 | 1.000 | 0.000 | 0.800 | 0.500 | 0/8/0/16 |
| Majority | 5 | 0.667 | 0.500 | 0.667 | 1.000 | 0.000 | 0.800 | 0.500 | 0/8/0/16 |
| Logistic | 1 | 0.560 | 0.510 | 0.647 | 0.688 | 0.333 | 0.667 | 0.514 | 3/6/5/11 |
| Logistic | 2 | 0.600 | 0.566 | 0.688 | 0.688 | 0.444 | 0.688 | 0.528 | 4/5/5/11 |
| Logistic | 3 | 0.600 | 0.566 | 0.688 | 0.688 | 0.444 | 0.688 | 0.569 | 4/5/5/11 |
| Logistic | 4 | 0.750 | 0.719 | 0.812 | 0.812 | 0.625 | 0.812 | 0.766 | 5/3/3/13 |
| Logistic | 5 | 0.583 | 0.531 | 0.688 | 0.688 | 0.375 | 0.688 | 0.633 | 3/5/5/11 |
| SVM | 1 | 0.680 | 0.556 | 0.667 | 1.000 | 0.111 | 0.800 | 0.611 | 1/8/0/16 |
| SVM | 2 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.639 | 0/9/0/16 |
| SVM | 3 | 0.680 | 0.556 | 0.667 | 1.000 | 0.111 | 0.800 | 0.660 | 1/8/0/16 |
| SVM | 4 | 0.667 | 0.500 | 0.667 | 1.000 | 0.000 | 0.800 | 0.719 | 0/8/0/16 |
| SVM | 5 | 0.750 | 0.656 | 0.750 | 0.938 | 0.375 | 0.833 | 0.711 | 3/5/1/15 |
| Random forest | 1 | 0.680 | 0.604 | 0.700 | 0.875 | 0.333 | 0.778 | 0.618 | 3/6/2/14 |
| Random forest | 2 | 0.600 | 0.542 | 0.667 | 0.750 | 0.333 | 0.706 | 0.701 | 3/6/4/12 |
| Random forest | 3 | 0.680 | 0.556 | 0.667 | 1.000 | 0.111 | 0.800 | 0.590 | 1/8/0/16 |
| Random forest | 4 | 0.667 | 0.562 | 0.700 | 0.875 | 0.250 | 0.778 | 0.781 | 2/6/2/14 |
| Random forest | 5 | 0.792 | 0.719 | 0.789 | 0.938 | 0.500 | 0.857 | 0.609 | 4/4/1/15 |
| Age only | 1 | 0.800 | 0.722 | 0.762 | 1.000 | 0.444 | 0.865 | 0.701 | 4/5/0/16 |
| Age only | 2 | 0.760 | 0.691 | 0.750 | 0.938 | 0.444 | 0.833 | 0.632 | 4/5/1/15 |
| Age only | 3 | 0.640 | 0.524 | 0.652 | 0.938 | 0.111 | 0.769 | 0.469 | 1/8/1/15 |
| Age only | 4 | 0.792 | 0.719 | 0.789 | 0.938 | 0.500 | 0.857 | 0.715 | 4/4/1/15 |
| Age only | 5 | 0.833 | 0.750 | 0.800 | 1.000 | 0.500 | 0.889 | 0.621 | 4/4/0/16 |

</details>

<details><summary>SlacklineLvl11 / CGX Quick-32r / 500 Hz</summary>

| Fold | Train participants | Test participants | Test no / yes |
| ---: | ---: | ---: | ---: |
| 1 | 97 | 25 | 9 / 16 |
| 2 | 97 | 25 | 9 / 16 |
| 3 | 98 | 24 | 9 / 15 |
| 4 | 98 | 24 | 9 / 15 |
| 5 | 98 | 24 | 8 / 16 |

| Model | Fold | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | TN/FP/FN/TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Majority | 1 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.500 | 0/9/0/16 |
| Majority | 2 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.500 | 0/9/0/16 |
| Majority | 3 | 0.625 | 0.500 | 0.625 | 1.000 | 0.000 | 0.769 | 0.500 | 0/9/0/15 |
| Majority | 4 | 0.625 | 0.500 | 0.625 | 1.000 | 0.000 | 0.769 | 0.500 | 0/9/0/15 |
| Majority | 5 | 0.667 | 0.500 | 0.667 | 1.000 | 0.000 | 0.800 | 0.500 | 0/8/0/16 |
| Logistic | 1 | 0.680 | 0.653 | 0.750 | 0.750 | 0.556 | 0.750 | 0.653 | 5/4/4/12 |
| Logistic | 2 | 0.440 | 0.392 | 0.562 | 0.562 | 0.222 | 0.562 | 0.451 | 2/7/7/9 |
| Logistic | 3 | 0.500 | 0.489 | 0.615 | 0.533 | 0.444 | 0.571 | 0.489 | 4/5/7/8 |
| Logistic | 4 | 0.458 | 0.367 | 0.550 | 0.733 | 0.000 | 0.629 | 0.430 | 0/9/4/11 |
| Logistic | 5 | 0.667 | 0.656 | 0.786 | 0.688 | 0.625 | 0.733 | 0.797 | 5/3/5/11 |
| SVM | 1 | 0.640 | 0.524 | 0.652 | 0.938 | 0.111 | 0.769 | 0.708 | 1/8/1/15 |
| SVM | 2 | 0.680 | 0.556 | 0.667 | 1.000 | 0.111 | 0.800 | 0.681 | 1/8/0/16 |
| SVM | 3 | 0.625 | 0.522 | 0.636 | 0.933 | 0.111 | 0.757 | 0.452 | 1/8/1/14 |
| SVM | 4 | 0.542 | 0.456 | 0.600 | 0.800 | 0.111 | 0.686 | 0.556 | 1/8/3/12 |
| SVM | 5 | 0.708 | 0.594 | 0.714 | 0.938 | 0.250 | 0.811 | 0.789 | 2/6/1/15 |
| Random forest | 1 | 0.720 | 0.635 | 0.714 | 0.938 | 0.333 | 0.811 | 0.750 | 3/6/1/15 |
| Random forest | 2 | 0.800 | 0.747 | 0.789 | 0.938 | 0.556 | 0.857 | 0.750 | 5/4/1/15 |
| Random forest | 3 | 0.667 | 0.578 | 0.667 | 0.933 | 0.222 | 0.778 | 0.459 | 2/7/1/14 |
| Random forest | 4 | 0.500 | 0.400 | 0.571 | 0.800 | 0.000 | 0.667 | 0.467 | 0/9/3/12 |
| Random forest | 5 | 0.792 | 0.750 | 0.824 | 0.875 | 0.625 | 0.848 | 0.805 | 5/3/2/14 |
| Age only | 1 | 0.880 | 0.833 | 0.842 | 1.000 | 0.667 | 0.914 | 0.767 | 6/3/0/16 |
| Age only | 2 | 0.760 | 0.740 | 0.812 | 0.812 | 0.667 | 0.812 | 0.684 | 6/3/3/13 |
| Age only | 3 | 0.708 | 0.611 | 0.682 | 1.000 | 0.222 | 0.811 | 0.530 | 2/7/0/15 |
| Age only | 4 | 0.708 | 0.633 | 0.700 | 0.933 | 0.333 | 0.800 | 0.696 | 3/6/1/14 |
| Age only | 5 | 0.708 | 0.656 | 0.765 | 0.812 | 0.500 | 0.788 | 0.641 | 4/4/3/13 |

</details>

<details><summary>SlacklineLvl6 / CGX Quick-32r / 500 Hz</summary>

| Fold | Train participants | Test participants | Test no / yes |
| ---: | ---: | ---: | ---: |
| 1 | 97 | 25 | 9 / 16 |
| 2 | 97 | 25 | 9 / 16 |
| 3 | 98 | 24 | 9 / 15 |
| 4 | 98 | 24 | 9 / 15 |
| 5 | 98 | 24 | 8 / 16 |

| Model | Fold | Accuracy | Balanced accuracy | Precision | Recall | Specificity | F1 | AUROC | TN/FP/FN/TP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Majority | 1 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.500 | 0/9/0/16 |
| Majority | 2 | 0.640 | 0.500 | 0.640 | 1.000 | 0.000 | 0.780 | 0.500 | 0/9/0/16 |
| Majority | 3 | 0.625 | 0.500 | 0.625 | 1.000 | 0.000 | 0.769 | 0.500 | 0/9/0/15 |
| Majority | 4 | 0.625 | 0.500 | 0.625 | 1.000 | 0.000 | 0.769 | 0.500 | 0/9/0/15 |
| Majority | 5 | 0.667 | 0.500 | 0.667 | 1.000 | 0.000 | 0.800 | 0.500 | 0/8/0/16 |
| Logistic | 1 | 0.640 | 0.597 | 0.706 | 0.750 | 0.444 | 0.727 | 0.625 | 4/5/4/12 |
| Logistic | 2 | 0.760 | 0.691 | 0.750 | 0.938 | 0.444 | 0.833 | 0.681 | 4/5/1/15 |
| Logistic | 3 | 0.542 | 0.478 | 0.611 | 0.733 | 0.222 | 0.667 | 0.489 | 2/7/4/11 |
| Logistic | 4 | 0.375 | 0.344 | 0.500 | 0.467 | 0.222 | 0.483 | 0.407 | 2/7/8/7 |
| Logistic | 5 | 0.750 | 0.719 | 0.812 | 0.812 | 0.625 | 0.812 | 0.719 | 5/3/3/13 |
| SVM | 1 | 0.600 | 0.469 | 0.625 | 0.938 | 0.000 | 0.750 | 0.750 | 0/9/1/15 |
| SVM | 2 | 0.680 | 0.556 | 0.667 | 1.000 | 0.111 | 0.800 | 0.729 | 1/8/0/16 |
| SVM | 3 | 0.625 | 0.522 | 0.636 | 0.933 | 0.111 | 0.757 | 0.696 | 1/8/1/14 |
| SVM | 4 | 0.417 | 0.356 | 0.529 | 0.600 | 0.111 | 0.562 | 0.393 | 1/8/6/9 |
| SVM | 5 | 0.708 | 0.594 | 0.714 | 0.938 | 0.250 | 0.811 | 0.773 | 2/6/1/15 |
| Random forest | 1 | 0.760 | 0.691 | 0.750 | 0.938 | 0.444 | 0.833 | 0.785 | 4/5/1/15 |
| Random forest | 2 | 0.800 | 0.747 | 0.789 | 0.938 | 0.556 | 0.857 | 0.764 | 5/4/1/15 |
| Random forest | 3 | 0.625 | 0.544 | 0.650 | 0.867 | 0.222 | 0.743 | 0.593 | 2/7/2/13 |
| Random forest | 4 | 0.583 | 0.511 | 0.632 | 0.800 | 0.222 | 0.706 | 0.541 | 2/7/3/12 |
| Random forest | 5 | 0.667 | 0.625 | 0.750 | 0.750 | 0.500 | 0.750 | 0.797 | 4/4/4/12 |
| Age only | 1 | 0.800 | 0.771 | 0.824 | 0.875 | 0.667 | 0.848 | 0.757 | 6/3/2/14 |
| Age only | 2 | 0.800 | 0.771 | 0.824 | 0.875 | 0.667 | 0.848 | 0.684 | 6/3/2/14 |
| Age only | 3 | 0.708 | 0.611 | 0.682 | 1.000 | 0.222 | 0.811 | 0.541 | 2/7/0/15 |
| Age only | 4 | 0.667 | 0.600 | 0.684 | 0.867 | 0.333 | 0.765 | 0.696 | 3/6/2/13 |
| Age only | 5 | 0.750 | 0.688 | 0.778 | 0.875 | 0.500 | 0.824 | 0.684 | 4/4/2/14 |

</details>
