# Detailed BALLADEER EEG model evaluation

## Protocol

This internal retrospective evaluation reused 677 private recording summaries, with 591 evaluated recordings from 136 participants across seven strata. The Phase 4.4 participant folds were reused within each condition, device, rate and montage. The two 256 Hz strata were skipped because each contained only one definite negative. The endpoint is released participant-level yes/no assessment. Recruitment is separate and undetermined labels remain excluded. [Baseline protocol](EEG_BASELINE_RESULTS.md)

The fixed logistic and random forest specifications compare age, EEG and their combination on identical folds. The age-only comparator uses logistic regression. Forest class weighting was a fixed sensitivity test using training class frequencies. The SVM uses a sigmoid fitted on inner participant-disjoint out-of-fold predictions from the outer training data. The imputation and scaling steps are fitted inside the relevant training folds. No tuning or model selection was performed.

Each ablation removes one group from age-plus-EEG logistic regression while retaining age. The groups are absolute and relative band powers, theta/beta ratio, time-domain statistics (MAD, line length, Hjorth activity and mobility), and complexity (Hjorth complexity and entropy). Correlations across features prevent interpreting an ablation as an isolated physiological effect.

Participant intervals use 2,000 paired, class-stratified bootstrap draws of fixed held-out predictions. They capture conditional participant variability without model refitting, split uncertainty or multiplicity correction. Positive AUROC differences and negative Brier differences favor the candidate. Pooled AUROC compares predictions across fold models, so mean fold AUROC is reported alongside it. Expected calibration error (ECE) uses five equal-width bins. Curves omit bins with fewer than five participants, and their precision is limited by cohort size. [scikit-learn probability calibration](https://scikit-learn.org/1.6/modules/calibration.html) ? [Van Calster et al.](https://pubmed.ncbi.nlm.nih.gov/31842878/)

## Main findings

- Robots EPOC X pooled AUROC was 0.787 for age, 0.810 for EEG-only forest, and 0.798 for the combined forest. The combined-minus-age difference was +0.011 (95% interval ?0.107 to +0.129). Its Brier difference was ?0.006 (?0.047 to +0.036). Adding EEG to logistic regression gave AUROC difference ?0.119 (?0.274 to +0.023) and worsened Brier by +0.088 (+0.006 to +0.176). These results leave an incremental EEG benefit beyond age unestablished.
- For Robots EPOC X, the age-only and combined-forest AUROCs were 0.512 and 0.397 below age 12 (7 negatives and 18 positives) and 0.832 and 0.913 at age 12 or above (24 negatives and 13 positives). The younger and older subgroups have different class mixes. Treat this reversal as exploratory. In CogniFit EPOC X, age scored 0.826 versus 0.727 for the combined forest.
- In both EPOC Plus 128 Hz cohorts, 42 of 50 participants were positive. Unweighted and class-weighted forests predicted every held-out participant positive. Scores varied but stayed above 0.5. Training prevalence was 82.5?85.0%, and reweighting failed to restore specificity. This is consistent with imbalance and weak separation at the decision threshold. Device, task and cohort selection effects cannot be isolated by these comparisons.
- For the combined forest, lower coverage (<90%) had worse Brier error in Slackline L1 (0.223 vs 0.199) but better error in L6 (0.195 vs 0.210). The low-coverage Robots EPOC X subgroup had two positive participants and no negatives. Available quality evidence does not support a general threshold-performance relationship. Coverage measures the proportion of observed samples included in usable windows. It cannot establish absence of artifacts.
- The reference controls for future fusion are age alone and training prevalence. Keep the Robots EPOC X EEG forest as a conditional research comparison and logistic regression as a transparent benchmark. No EEG model has earned a validated reliability weight. Exclude the tested EPOC Plus forests from candidate scoring at the tested threshold. Future candidate selection requires an independent age-balanced cohort, paired modalities, prespecified calibration and quality checks, and assessment of incremental value. These results establish neither clinical validity nor transfer to Indian children.

- Ablations showed no stable winning feature family. Removing powers reduced Brier error from 0.282 to 0.245 in Robots EPOC X while increasing it from 0.304 to 0.330 in Slackline L1. This motivates validation of family-level robustness without selecting a subset from these outer-fold results.

## Calibration figure

![Aggregate held-out calibration curves](EEG_CALIBRATION.png)

## Reproduction

Use the Phase 4.4 private recording-summary export. The command emits aggregate JSON. Predictions and fitted models stay in memory. Run the optional plotter with Matplotlib in a separate environment using that JSON on stdin.

~~~powershell
& .\.venv\Scripts\python.exe -B scripts/evaluate_balladeer_eeg_models.py --dataset $env:BALLADEER_DATASET_DIR --feature-dir $run
~~~

## Complete metrics

Threshold 0.5. Matrices list TN/FP/FN/TP. Parenthesized intervals are 95% conditional paired-bootstrap intervals. Age and quality subgroup estimates require five participants per class, with fixed cutoffs of 12 years and 90% coverage.


<details><summary>AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz</summary>

| Model | Pooled AUROC | Mean fold AUROC | Balanced accuracy | Brier | Log loss | ECE | Confusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| age | 0.497 | 0.699 | 0.500 | 0.137 | 0.453 | 0.050 | 0/8/0/42 |
| eeg_logistic | 0.512 | 0.535 | 0.565 | 0.195 | 1.085 | 0.176 | 2/6/5/37 |
| age_eeg_logistic | 0.500 | 0.522 | 0.565 | 0.196 | 1.092 | 0.183 | 2/6/5/37 |
| eeg_forest | 0.494 | 0.604 | 0.500 | 0.147 | 0.469 | 0.083 | 0/8/0/42 |
| age_eeg_forest | 0.479 | 0.579 | 0.500 | 0.146 | 0.468 | 0.114 | 0/8/0/42 |
| balanced_eeg_forest | 0.515 | 0.565 | 0.500 | 0.142 | 0.458 | 0.063 | 0/8/0/42 |
| eeg_svm_sigmoid | 0.432 | 0.449 | 0.500 | 0.139 | 0.460 | 0.047 | 0/8/0/42 |
| drop_power | 0.405 | 0.444 | 0.613 | 0.156 | 1.132 | 0.155 | 2/6/1/41 |
| drop_ratio | 0.500 | 0.522 | 0.503 | 0.205 | 1.096 | 0.191 | 1/7/5/37 |
| drop_time | 0.497 | 0.510 | 0.565 | 0.194 | 0.899 | 0.170 | 2/6/5/37 |
| drop_complexity | 0.571 | 0.572 | 0.565 | 0.195 | 1.027 | 0.196 | 2/6/5/37 |
| prevalence | 0.411 | 0.500 | 0.500 | 0.136 | 0.445 | 0.000 | 0/8/0/42 |

| Candidate / reference | Candidate AUROC | Delta AUROC | Delta Brier |
| --- | --- | --- | --- |
| eeg_logistic / age | 0.512 [0.307, 0.726] | 0.015 [-0.156, 0.196] | 0.058 [-0.007, 0.133] |
| age_eeg_logistic / age | 0.500 [0.289, 0.720] | 0.003 [-0.171, 0.183] | 0.058 [-0.006, 0.133] |
| eeg_forest / age | 0.494 [0.315, 0.679] | -0.003 [-0.259, 0.286] | 0.010 [-0.009, 0.028] |
| age_eeg_forest / age | 0.479 [0.298, 0.670] | -0.018 [-0.268, 0.241] | 0.009 [-0.009, 0.025] |
| drop_power / full combined logistic | 0.405 [0.164, 0.676] | -0.095 [-0.214, -0.003] | -0.039 [-0.091, -0.002] |
| drop_ratio / full combined logistic | 0.500 [0.292, 0.711] | 0.000 [-0.036, 0.030] | 0.009 [0.001, 0.021] |
| drop_time / full combined logistic | 0.497 [0.292, 0.711] | -0.003 [-0.039, 0.039] | -0.002 [-0.008, 0.005] |
| drop_complexity / full combined logistic | 0.571 [0.375, 0.762] | 0.071 [0.009, 0.158] | -0.001 [-0.013, 0.010] |

| Subgroup | No / Yes | Age AUROC / Brier | EEG forest AUROC / Brier | Combined forest AUROC / Brier |
| --- | --- | --- | --- | --- |
| under_12 | 5 / 21 | 0.448 / 0.159 | 0.438 / 0.176 | 0.457 / 0.171 |
| 12_or_older | 3 / 21 | Insufficient support | Insufficient support | Insufficient support |
| below_90_percent | 0 / 2 | Insufficient support | Insufficient support | Insufficient support |
| at_least_90_percent | 8 / 40 | 0.503 / 0.142 | 0.484 / 0.152 | 0.472 / 0.151 |

</details>


- AttentionRobotsDesktop / Emotiv EPOC Plus / 256 Hz skipped, class counts [1, 2].

<details><summary>AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz</summary>

| Model | Pooled AUROC | Mean fold AUROC | Balanced accuracy | Brier | Log loss | ECE | Confusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| age | 0.787 | 0.803 | 0.645 | 0.194 | 0.573 | 0.062 | 20/11/11/20 |
| eeg_logistic | 0.621 | 0.620 | 0.565 | 0.310 | 1.330 | 0.255 | 15/16/11/20 |
| age_eeg_logistic | 0.668 | 0.679 | 0.645 | 0.282 | 1.194 | 0.218 | 19/12/10/21 |
| eeg_forest | 0.810 | 0.805 | 0.823 | 0.188 | 0.565 | 0.187 | 23/8/3/28 |
| age_eeg_forest | 0.798 | 0.810 | 0.790 | 0.188 | 0.566 | 0.162 | 23/8/5/26 |
| balanced_eeg_forest | 0.806 | 0.805 | 0.790 | 0.188 | 0.565 | 0.185 | 23/8/5/26 |
| eeg_svm_sigmoid | 0.516 | 0.503 | 0.484 | 0.251 | 0.697 | 0.123 | 11/20/12/19 |
| drop_power | 0.713 | 0.728 | 0.661 | 0.245 | 0.888 | 0.161 | 20/11/10/21 |
| drop_ratio | 0.669 | 0.675 | 0.661 | 0.279 | 1.145 | 0.214 | 20/11/10/21 |
| drop_time | 0.641 | 0.640 | 0.613 | 0.302 | 1.323 | 0.246 | 18/13/11/20 |
| drop_complexity | 0.675 | 0.679 | 0.645 | 0.286 | 1.196 | 0.246 | 19/12/10/21 |
| prevalence | 0.475 | 0.500 | 0.484 | 0.250 | 0.694 | 0.000 | 24/7/25/6 |

| Candidate / reference | Candidate AUROC | Delta AUROC | Delta Brier |
| --- | --- | --- | --- |
| eeg_logistic / age | 0.621 [0.484, 0.751] | -0.165 [-0.335, -0.012] | 0.116 [0.031, 0.212] |
| age_eeg_logistic / age | 0.668 [0.539, 0.794] | -0.119 [-0.274, 0.023] | 0.088 [0.006, 0.176] |
| eeg_forest / age | 0.810 [0.677, 0.923] | 0.023 [-0.096, 0.143] | -0.006 [-0.048, 0.036] |
| age_eeg_forest / age | 0.798 [0.668, 0.915] | 0.011 [-0.107, 0.129] | -0.006 [-0.047, 0.036] |
| drop_power / full combined logistic | 0.713 [0.586, 0.832] | 0.045 [-0.004, 0.097] | -0.037 [-0.073, -0.005] |
| drop_ratio / full combined logistic | 0.669 [0.535, 0.796] | 0.001 [-0.019, 0.021] | -0.003 [-0.014, 0.008] |
| drop_time / full combined logistic | 0.641 [0.509, 0.777] | -0.027 [-0.095, 0.024] | 0.020 [-0.012, 0.062] |
| drop_complexity / full combined logistic | 0.675 [0.542, 0.799] | 0.007 [-0.016, 0.033] | 0.004 [-0.008, 0.017] |

| Subgroup | No / Yes | Age AUROC / Brier | EEG forest AUROC / Brier | Combined forest AUROC / Brier |
| --- | --- | --- | --- | --- |
| under_12 | 7 / 18 | 0.512 / 0.210 | 0.429 / 0.239 | 0.397 / 0.238 |
| 12_or_older | 24 / 13 | 0.832 / 0.183 | 0.917 / 0.153 | 0.913 / 0.154 |
| below_90_percent | 0 / 2 | Insufficient support | Insufficient support | Insufficient support |
| at_least_90_percent | 31 / 29 | 0.783 / 0.196 | 0.809 / 0.188 | 0.801 / 0.188 |

</details>


<details><summary>Cognifit / Emotiv EPOC Plus / 128 Hz</summary>

| Model | Pooled AUROC | Mean fold AUROC | Balanced accuracy | Brier | Log loss | ECE | Confusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| age | 0.423 | 0.357 | 0.500 | 0.140 | 0.463 | 0.035 | 0/8/0/42 |
| eeg_logistic | 0.408 | 0.457 | 0.440 | 0.209 | 1.094 | 0.186 | 0/8/5/37 |
| age_eeg_logistic | 0.414 | 0.444 | 0.440 | 0.211 | 1.155 | 0.189 | 0/8/5/37 |
| eeg_forest | 0.515 | 0.510 | 0.500 | 0.152 | 0.487 | 0.093 | 0/8/0/42 |
| age_eeg_forest | 0.530 | 0.604 | 0.500 | 0.149 | 0.475 | 0.052 | 0/8/0/42 |
| balanced_eeg_forest | 0.420 | 0.418 | 0.500 | 0.155 | 0.497 | 0.079 | 0/8/0/42 |
| eeg_svm_sigmoid | 0.393 | 0.269 | 0.500 | 0.139 | 0.456 | 0.020 | 0/8/0/42 |
| drop_power | 0.336 | 0.321 | 0.452 | 0.202 | 0.900 | 0.176 | 0/8/4/38 |
| drop_ratio | 0.405 | 0.419 | 0.515 | 0.209 | 1.093 | 0.173 | 1/7/4/38 |
| drop_time | 0.393 | 0.444 | 0.440 | 0.211 | 1.442 | 0.190 | 0/8/5/37 |
| drop_complexity | 0.381 | 0.400 | 0.440 | 0.221 | 1.228 | 0.199 | 0/8/5/37 |
| prevalence | 0.411 | 0.500 | 0.500 | 0.136 | 0.445 | 0.000 | 0/8/0/42 |

| Candidate / reference | Candidate AUROC | Delta AUROC | Delta Brier |
| --- | --- | --- | --- |
| eeg_logistic / age | 0.408 [0.164, 0.661] | -0.015 [-0.345, 0.305] | 0.069 [0.009, 0.137] |
| age_eeg_logistic / age | 0.414 [0.176, 0.658] | -0.009 [-0.339, 0.299] | 0.071 [0.011, 0.139] |
| eeg_forest / age | 0.515 [0.309, 0.711] | 0.092 [-0.137, 0.338] | 0.012 [-0.013, 0.037] |
| age_eeg_forest / age | 0.530 [0.327, 0.717] | 0.107 [-0.100, 0.335] | 0.009 [-0.015, 0.031] |
| drop_power / full combined logistic | 0.336 [0.131, 0.560] | -0.077 [-0.310, 0.214] | -0.010 [-0.061, 0.034] |
| drop_ratio / full combined logistic | 0.405 [0.176, 0.646] | -0.009 [-0.098, 0.074] | -0.002 [-0.023, 0.021] |
| drop_time / full combined logistic | 0.393 [0.170, 0.631] | -0.021 [-0.080, 0.021] | -0.001 [-0.016, 0.015] |
| drop_complexity / full combined logistic | 0.381 [0.155, 0.622] | -0.033 [-0.086, 0.009] | 0.010 [-0.004, 0.028] |

| Subgroup | No / Yes | Age AUROC / Brier | EEG forest AUROC / Brier | Combined forest AUROC / Brier |
| --- | --- | --- | --- | --- |
| under_12 | 5 / 21 | 0.419 / 0.159 | 0.533 / 0.176 | 0.543 / 0.164 |
| 12_or_older | 3 / 21 | Insufficient support | Insufficient support | Insufficient support |
| below_90_percent | 2 / 6 | Insufficient support | Insufficient support | Insufficient support |
| at_least_90_percent | 6 / 36 | 0.326 / 0.131 | 0.551 / 0.136 | 0.569 / 0.134 |

</details>


- Cognifit / Emotiv EPOC Plus / 256 Hz skipped, class counts [1, 2].

<details><summary>Cognifit / Emotiv EPOC X / 128 Hz</summary>

| Model | Pooled AUROC | Mean fold AUROC | Balanced accuracy | Brier | Log loss | ECE | Confusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| age | 0.826 | 0.826 | 0.694 | 0.187 | 0.558 | 0.064 | 22/9/10/21 |
| eeg_logistic | 0.548 | 0.543 | 0.532 | 0.351 | 1.727 | 0.279 | 19/12/17/14 |
| age_eeg_logistic | 0.563 | 0.567 | 0.565 | 0.339 | 1.619 | 0.268 | 21/10/17/14 |
| eeg_forest | 0.706 | 0.722 | 0.661 | 0.218 | 0.626 | 0.066 | 21/10/11/20 |
| age_eeg_forest | 0.727 | 0.726 | 0.661 | 0.215 | 0.622 | 0.094 | 21/10/11/20 |
| balanced_eeg_forest | 0.710 | 0.722 | 0.677 | 0.217 | 0.626 | 0.090 | 21/10/10/21 |
| eeg_svm_sigmoid | 0.682 | 0.681 | 0.613 | 0.231 | 0.667 | 0.126 | 21/10/14/17 |
| drop_power | 0.642 | 0.625 | 0.645 | 0.286 | 1.001 | 0.202 | 20/11/11/20 |
| drop_ratio | 0.566 | 0.579 | 0.581 | 0.341 | 1.603 | 0.308 | 22/9/17/14 |
| drop_time | 0.591 | 0.594 | 0.629 | 0.318 | 1.509 | 0.233 | 23/8/15/16 |
| drop_complexity | 0.567 | 0.590 | 0.548 | 0.333 | 1.550 | 0.269 | 20/11/17/14 |
| prevalence | 0.475 | 0.500 | 0.484 | 0.250 | 0.694 | 0.000 | 24/7/25/6 |

| Candidate / reference | Candidate AUROC | Delta AUROC | Delta Brier |
| --- | --- | --- | --- |
| eeg_logistic / age | 0.548 [0.396, 0.692] | -0.278 [-0.446, -0.113] | 0.165 [0.074, 0.265] |
| age_eeg_logistic / age | 0.563 [0.411, 0.709] | -0.263 [-0.433, -0.099] | 0.152 [0.059, 0.253] |
| eeg_forest / age | 0.706 [0.567, 0.830] | -0.121 [-0.252, 0.011] | 0.031 [-0.014, 0.078] |
| age_eeg_forest / age | 0.727 [0.589, 0.851] | -0.099 [-0.214, 0.016] | 0.029 [-0.014, 0.072] |
| drop_power / full combined logistic | 0.642 [0.503, 0.777] | 0.079 [0.008, 0.160] | -0.053 [-0.107, -0.003] |
| drop_ratio / full combined logistic | 0.566 [0.415, 0.707] | 0.003 [-0.023, 0.031] | 0.003 [-0.013, 0.017] |
| drop_time / full combined logistic | 0.591 [0.436, 0.737] | 0.028 [-0.014, 0.075] | -0.021 [-0.043, 0.000] |
| drop_complexity / full combined logistic | 0.567 [0.414, 0.710] | 0.004 [-0.022, 0.030] | -0.006 [-0.017, 0.005] |

| Subgroup | No / Yes | Age AUROC / Brier | EEG forest AUROC / Brier | Combined forest AUROC / Brier |
| --- | --- | --- | --- | --- |
| under_12 | 5 / 16 | 0.569 / 0.185 | 0.338 / 0.272 | 0.250 / 0.284 |
| 12_or_older | 26 / 15 | 0.850 / 0.187 | 0.774 / 0.190 | 0.836 / 0.180 |
| below_90_percent | 3 / 3 | Insufficient support | Insufficient support | Insufficient support |
| at_least_90_percent | 28 / 28 | 0.809 / 0.197 | 0.686 / 0.224 | 0.709 / 0.221 |

</details>


<details><summary>SlacklineLvl1 / CGX Quick-32r / 500 Hz</summary>

| Model | Pooled AUROC | Mean fold AUROC | Balanced accuracy | Brier | Log loss | ECE | Confusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| age | 0.625 | 0.628 | 0.679 | 0.213 | 0.621 | 0.049 | 17/26/3/77 |
| eeg_logistic | 0.598 | 0.602 | 0.577 | 0.303 | 1.711 | 0.257 | 19/24/23/57 |
| age_eeg_logistic | 0.597 | 0.597 | 0.589 | 0.304 | 1.721 | 0.256 | 20/23/23/57 |
| eeg_forest | 0.643 | 0.660 | 0.595 | 0.213 | 0.618 | 0.057 | 13/30/9/71 |
| age_eeg_forest | 0.669 | 0.691 | 0.607 | 0.206 | 0.602 | 0.065 | 14/29/9/71 |
| balanced_eeg_forest | 0.640 | 0.653 | 0.565 | 0.217 | 0.622 | 0.042 | 11/32/10/70 |
| eeg_svm_sigmoid | 0.656 | 0.668 | 0.539 | 0.214 | 0.618 | 0.043 | 6/37/5/75 |
| drop_power | 0.554 | 0.559 | 0.517 | 0.330 | 1.623 | 0.295 | 16/27/27/53 |
| drop_ratio | 0.597 | 0.592 | 0.558 | 0.311 | 1.728 | 0.282 | 19/24/26/54 |
| drop_time | 0.621 | 0.617 | 0.594 | 0.292 | 1.563 | 0.237 | 21/22/24/56 |
| drop_complexity | 0.603 | 0.615 | 0.613 | 0.293 | 1.618 | 0.262 | 21/22/21/59 |
| prevalence | 0.486 | 0.500 | 0.500 | 0.227 | 0.647 | 0.000 | 0/43/0/80 |

| Candidate / reference | Candidate AUROC | Delta AUROC | Delta Brier |
| --- | --- | --- | --- |
| eeg_logistic / age | 0.598 [0.490, 0.703] | -0.027 [-0.180, 0.122] | 0.090 [0.022, 0.156] |
| age_eeg_logistic / age | 0.597 [0.489, 0.703] | -0.027 [-0.182, 0.122] | 0.091 [0.024, 0.159] |
| eeg_forest / age | 0.643 [0.540, 0.749] | 0.018 [-0.077, 0.119] | 0.000 [-0.019, 0.021] |
| age_eeg_forest / age | 0.669 [0.565, 0.769] | 0.045 [-0.051, 0.144] | -0.007 [-0.025, 0.013] |
| drop_power / full combined logistic | 0.554 [0.444, 0.662] | -0.043 [-0.097, 0.007] | 0.025 [-0.013, 0.065] |
| drop_ratio / full combined logistic | 0.597 [0.490, 0.707] | -0.000 [-0.023, 0.021] | 0.006 [-0.010, 0.023] |
| drop_time / full combined logistic | 0.621 [0.511, 0.725] | 0.024 [-0.002, 0.052] | -0.013 [-0.033, 0.004] |
| drop_complexity / full combined logistic | 0.603 [0.496, 0.708] | 0.006 [-0.013, 0.025] | -0.011 [-0.025, 0.000] |

| Subgroup | No / Yes | Age AUROC / Brier | EEG forest AUROC / Brier | Combined forest AUROC / Brier |
| --- | --- | --- | --- | --- |
| under_12 | 17 / 41 | 0.379 / 0.219 | 0.420 / 0.223 | 0.494 / 0.215 |
| 12_or_older | 26 / 39 | 0.808 / 0.207 | 0.744 / 0.204 | 0.765 / 0.198 |
| below_90_percent | 14 / 20 | 0.613 / 0.232 | 0.764 / 0.220 | 0.736 / 0.223 |
| at_least_90_percent | 29 / 60 | 0.636 / 0.206 | 0.635 / 0.211 | 0.674 / 0.199 |

</details>


<details><summary>SlacklineLvl11 / CGX Quick-32r / 500 Hz</summary>

| Model | Pooled AUROC | Mean fold AUROC | Balanced accuracy | Brier | Log loss | ECE | Confusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| age | 0.643 | 0.664 | 0.694 | 0.211 | 0.617 | 0.106 | 21/23/7/71 |
| eeg_logistic | 0.559 | 0.564 | 0.509 | 0.361 | 1.605 | 0.317 | 16/28/27/51 |
| age_eeg_logistic | 0.563 | 0.570 | 0.522 | 0.359 | 1.599 | 0.320 | 16/28/25/53 |
| eeg_forest | 0.636 | 0.646 | 0.619 | 0.218 | 0.631 | 0.070 | 15/29/8/70 |
| age_eeg_forest | 0.664 | 0.674 | 0.632 | 0.207 | 0.607 | 0.073 | 15/29/6/72 |
| balanced_eeg_forest | 0.650 | 0.654 | 0.582 | 0.218 | 0.630 | 0.050 | 14/30/12/66 |
| eeg_svm_sigmoid | 0.596 | 0.637 | 0.502 | 0.230 | 0.652 | 0.042 | 3/41/5/73 |
| drop_power | 0.601 | 0.596 | 0.586 | 0.325 | 1.224 | 0.290 | 20/24/22/56 |
| drop_ratio | 0.561 | 0.567 | 0.505 | 0.354 | 1.596 | 0.321 | 14/30/24/54 |
| drop_time | 0.568 | 0.575 | 0.515 | 0.357 | 1.493 | 0.316 | 16/28/26/52 |
| drop_complexity | 0.565 | 0.570 | 0.527 | 0.349 | 1.557 | 0.308 | 17/27/26/52 |
| prevalence | 0.483 | 0.500 | 0.500 | 0.231 | 0.654 | 0.000 | 0/44/0/78 |

| Candidate / reference | Candidate AUROC | Delta AUROC | Delta Brier |
| --- | --- | --- | --- |
| eeg_logistic / age | 0.559 [0.453, 0.659] | -0.084 [-0.234, 0.066] | 0.150 [0.083, 0.220] |
| age_eeg_logistic / age | 0.563 [0.456, 0.663] | -0.080 [-0.228, 0.067] | 0.149 [0.082, 0.219] |
| eeg_forest / age | 0.636 [0.524, 0.738] | -0.007 [-0.106, 0.088] | 0.008 [-0.015, 0.031] |
| age_eeg_forest / age | 0.664 [0.557, 0.767] | 0.021 [-0.075, 0.111] | -0.004 [-0.026, 0.018] |
| drop_power / full combined logistic | 0.601 [0.495, 0.702] | 0.038 [-0.018, 0.097] | -0.034 [-0.076, 0.004] |
| drop_ratio / full combined logistic | 0.561 [0.455, 0.663] | -0.001 [-0.016, 0.014] | -0.005 [-0.018, 0.007] |
| drop_time / full combined logistic | 0.568 [0.461, 0.667] | 0.005 [-0.022, 0.032] | -0.002 [-0.023, 0.019] |
| drop_complexity / full combined logistic | 0.565 [0.459, 0.665] | 0.002 [-0.016, 0.023] | -0.011 [-0.027, 0.004] |

| Subgroup | No / Yes | Age AUROC / Brier | EEG forest AUROC / Brier | Combined forest AUROC / Brier |
| --- | --- | --- | --- | --- |
| under_12 | 16 / 40 | 0.334 / 0.219 | 0.392 / 0.228 | 0.391 / 0.224 |
| 12_or_older | 28 / 38 | 0.820 / 0.203 | 0.727 / 0.210 | 0.778 / 0.192 |
| below_90_percent | 17 / 42 | 0.536 / 0.199 | 0.508 / 0.215 | 0.517 / 0.208 |
| at_least_90_percent | 27 / 36 | 0.708 / 0.221 | 0.689 / 0.221 | 0.733 / 0.205 |

</details>


<details><summary>SlacklineLvl6 / CGX Quick-32r / 500 Hz</summary>

| Model | Pooled AUROC | Mean fold AUROC | Balanced accuracy | Brier | Log loss | ECE | Confusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| age | 0.652 | 0.672 | 0.687 | 0.207 | 0.609 | 0.116 | 21/23/8/70 |
| eeg_logistic | 0.590 | 0.584 | 0.565 | 0.309 | 1.637 | 0.256 | 17/27/20/58 |
| age_eeg_logistic | 0.591 | 0.583 | 0.570 | 0.307 | 1.610 | 0.256 | 18/26/21/57 |
| eeg_forest | 0.685 | 0.696 | 0.623 | 0.207 | 0.606 | 0.039 | 17/27/11/67 |
| age_eeg_forest | 0.697 | 0.705 | 0.658 | 0.205 | 0.601 | 0.035 | 19/25/9/69 |
| balanced_eeg_forest | 0.684 | 0.693 | 0.616 | 0.210 | 0.608 | 0.061 | 17/27/12/66 |
| eeg_svm_sigmoid | 0.636 | 0.668 | 0.478 | 0.233 | 0.661 | 0.077 | 2/42/7/71 |
| drop_power | 0.555 | 0.573 | 0.554 | 0.308 | 1.628 | 0.254 | 16/28/20/58 |
| drop_ratio | 0.592 | 0.570 | 0.568 | 0.313 | 1.612 | 0.272 | 19/25/23/55 |
| drop_time | 0.585 | 0.586 | 0.575 | 0.322 | 1.427 | 0.288 | 19/25/22/56 |
| drop_complexity | 0.587 | 0.593 | 0.584 | 0.307 | 1.593 | 0.267 | 17/27/17/61 |
| prevalence | 0.483 | 0.500 | 0.500 | 0.231 | 0.654 | 0.000 | 0/44/0/78 |

| Candidate / reference | Candidate AUROC | Delta AUROC | Delta Brier |
| --- | --- | --- | --- |
| eeg_logistic / age | 0.590 [0.482, 0.699] | -0.062 [-0.208, 0.083] | 0.102 [0.037, 0.167] |
| age_eeg_logistic / age | 0.591 [0.482, 0.700] | -0.061 [-0.205, 0.086] | 0.101 [0.036, 0.166] |
| eeg_forest / age | 0.685 [0.582, 0.781] | 0.033 [-0.054, 0.122] | 0.000 [-0.021, 0.021] |
| age_eeg_forest / age | 0.697 [0.593, 0.791] | 0.045 [-0.039, 0.135] | -0.002 [-0.023, 0.020] |
| drop_power / full combined logistic | 0.555 [0.443, 0.666] | -0.036 [-0.100, 0.024] | 0.001 [-0.041, 0.043] |
| drop_ratio / full combined logistic | 0.592 [0.485, 0.701] | 0.001 [-0.034, 0.037] | 0.006 [-0.018, 0.029] |
| drop_time / full combined logistic | 0.585 [0.479, 0.695] | -0.005 [-0.036, 0.023] | 0.015 [-0.003, 0.036] |
| drop_complexity / full combined logistic | 0.587 [0.478, 0.700] | -0.003 [-0.026, 0.017] | -0.001 [-0.015, 0.014] |

| Subgroup | No / Yes | Age AUROC / Brier | EEG forest AUROC / Brier | Combined forest AUROC / Brier |
| --- | --- | --- | --- | --- |
| under_12 | 16 / 41 | 0.345 / 0.215 | 0.459 / 0.215 | 0.473 / 0.215 |
| 12_or_older | 28 / 37 | 0.833 / 0.199 | 0.754 / 0.200 | 0.779 / 0.196 |
| below_90_percent | 13 / 27 | 0.553 / 0.213 | 0.721 / 0.197 | 0.718 / 0.195 |
| at_least_90_percent | 31 / 51 | 0.705 / 0.204 | 0.677 / 0.212 | 0.697 / 0.210 |

</details>
