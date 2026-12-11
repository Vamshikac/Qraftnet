# Recording-level EEG research inference

This local research bundle estimates the score for definite released BALLADEER assessment status (`yes` versus `no`). Its three models are the fixed EEG-only random forest, age-only logistic regression, and a constant training-cohort prevalence comparator. The protocol, hardware and population scope are limited to the retrospective BALLADEER `AttentionRobotsDesktop` EPOC X cohort. The bundle has no clinical validation and provides no instantaneous attention-state labels. Age is a confounder. EEG's added predictive value beyond age remains inconclusive. In Phase 4.5 the combined forest minus age-only pooled AUROC was +0.011, with a 95% conditional interval of −0.107 to +0.129. [Baseline report](../experiments/EEG_BASELINE_RESULTS.md) · [Detailed evaluation](../experiments/EEG_MODEL_EVALUATION.md)

## Training and artifact

The refit uses all eligible definite assessments in the selected stratum. It reuses the seed-42 forest (200 trees, square-root feature sampling, minimum leaf size 2) and age pipeline (median imputation, standard scaling and L2 logistic regression with C=1). The prevalence model returns the fraction of positive training participants. The refit is distinct from the earlier grouped evaluation. Matching outputs on training recordings before and after loading verifies serialization and integration only.

Run from the repository root in the existing Python 3.12 virtual environment. Set `BALLADEER_DATASET_DIR` to the extracted release and `$run` to the existing private recording-feature directory. See the baseline report for the private feature export command.

~~~powershell
$artifacts = Join-Path $env:LOCALAPPDATA 'QRAFT-Net\Phase46'
& .\.venv\Scripts\python.exe -B scripts/fit_balladeer_eeg_research.py --feature-dir $run --artifact-dir $artifacts --smoke-recordings 5
~~~

The script creates a unique `.qraft-eeg-model` file in the configured external directory and emits aggregate counts plus the artifact filename. It reads the release and feature archives in place. The bundle contains the fitted estimators and a manifest with the model target, input schema and order, preprocessing settings, versions, class counts and payload SHA-256. Keep the bundle in restricted local storage. Fitted estimators derive from participant data. The loader validates the manifest and requires matching Python and dependency versions before deserialization. The hash detects payload changes. Pass `trusted_local=True` only for a locally generated bundle whose provenance you trust, since Joblib loading can execute code. [scikit-learn 1.6 persistence guidance](https://scikit-learn.org/1.6/model_persistence.html)

The local refit used 238 features from 62 participants with one recording each (31 definite yes, 31 definite no). Eleven summaries with undetermined assessment were excluded. Reprocessing five selected release recordings reproduced each archived feature vector exactly. All five passed inference quality checks and produced identical results before saving and after loading. These are integration checks on refit inputs. They do not estimate generalization or withholding rates.

The implementation reuses Python 3.12.10, NumPy 2.2.6, SciPy 1.15.3, scikit-learn 1.6.1, Joblib 1.4.2, and threadpoolctl 3.6.0. All 48 tests passed, including six new inference tests. The dependency consistency check passed.

## Inference contract

- Use `summarize_completed_recording` with the finalized sample iterator and the existing `EEGMetadata`, or provide a `RecordingInput` from the equivalent versioned feature pipeline. Preserve the original recording and provenance boundaries. This model requires the entire completed recording summarized by the Phase 4.3 medians. A four-second window, rolling buffer or unfinished stream is ineligible.
- Compatible inputs are BALLADEER Robots EPOC X at native 128 Hz with the exact ordered 14 channels, 17 features per channel (238 cells in channel-major order), schema 1 and the original offline preprocessing settings. Metadata preserves microvolts, the source timestamp epoch and the release's unverified reference. Allow genuine release inputs and lossless replay with source samples, timestamps and counters preserved. Paced emission time belongs to the adapter and must stay separate from source time.
- The EEG branch requires at least 90% of observed samples covered by usable windows, at least three usable windows, and at least three valid contributing windows for every finite feature cell. The 90% rule is a conservative engineering gate from the Phase 4.5 sensitivity split. Its impact on predictive validity, class coverage and applicability to new cohorts requires independent study. Coverage uses observed rows as the denominator, so it does not directly quantify packets that never arrived. The existing preprocessing also guards against filtering across discontinuities. [Preprocessing](EEG_PREPROCESSING.md) · [Feature extraction](EEG_FEATURE_EXTRACTION.md)
- `InferenceResult` returns signal-quality counts and coverage, withholding reasons, the raw positive-class EEG probability when eligible, and a separate uncertainty field. The forest probability is uncalibrated. Individual uncertainty remains unavailable, even when the input passes QC. Age and historical prevalence are separate controls. The age score requires a compatible completed input and a finite positive age in years. The prevalence value describes the refit cohort and is constant even when the EEG branch abstains. Neither comparator substitutes for a withheld EEG score.

~~~python
from qraftnet.eeg.inference import load_research_bundle, summarize_completed_recording

model = load_research_bundle(artifact_path, trusted_local=True)
summary = summarize_completed_recording(
    samples, metadata, condition="AttentionRobotsDesktop", origin="balladeer_release",
)
result = model.predict(summary, age_years=age_years)
~~~

`samples` is the private recording iterator from the acquisition or ingestion adapter. Keep inputs and results private. The future virtual source can exercise the summary and inference interface with compatible lossless replay. Synthetic, fault-modified, resampled and physical input can exercise the interface's withholding behavior. Physical devices, changed montages and new protocols require separate validation before a model can consume them. Future fusion code must consume withholding reasons, quality, probability and uncertainty separately and validate calibration on independent paired data.
