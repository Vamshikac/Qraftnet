# Historical BALLADEER demo

Run from the repository root with the existing Python 3.12 environment. The command uses the verified local release and the saved Phase 4.6 bundle from Python's Windows Store local storage. Adjust the paths if either is installed elsewhere. Pass only a known, locally generated bundle to `--trusted-bundle`.

After setting up the normal portal environment, install the optional research dependencies:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements/eeg-models.txt
$dataset = Read-Host 'Path to the extracted release folder containing users_demographics.json'
& .\.venv\Scripts\python.exe -B scripts/demo_balladeer_historical.py --dataset $dataset --case 1
```

This runs the matched replay and Robot Game scores without inference. For the standalone graphical replay monitor, run `& .\.venv\Scripts\python.exe -B scripts/run_virtual_eeg.py --port 8760 --balladeer-dataset $dataset` and open [the local EEG monitor](http://127.0.0.1:8760/). The saved bundle remains a separate private dependency for the inference example and requires the versions in its manifest, including Python 3.12.10 for the current bundle.

```powershell
$dataset = Join-Path $env:USERPROFILE 'Downloads\BALLADEER ADHD DATASET\BALLADEER ADHD DATASET'
$artifactDir = Join-Path $env:LOCALAPPDATA 'Packages\PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0\LocalCache\Local\QRAFT-Net\Phase46'
$artifact = (Get-ChildItem -LiteralPath $artifactDir -Filter '*.qraft-eeg-model' -File).FullName
& .\.venv\Scripts\python.exe -B scripts/demo_balladeer_historical.py --dataset $dataset --case 1 --trusted-bundle $artifact |
    Tee-Object -FilePath tmp/historical-balladeer-demo.json
```

The ordinal selects a stable case for the same release from verified EEG and Robot Game pairs in the saved model's device stratum. The command outputs the exported block scores without unit conversion. The original files, direct identifiers, age, assessment label, samples, and exact recording timestamps stay private. The command uses an accelerated playback clock to check full lossless replay while retaining native sample times in memory. The resulting file is Git-ignored. Omit the bundle option for the replay and game demonstration when the saved model is unavailable.

The EEG random forest requires the complete Attention Robots Desktop recording from Emotiv EPOC X at 128 Hz with the exact 14-channel order, feature schema 1, 17 features per channel, and the Phase 4 preprocessing and support checks. The saved age-only pipeline consumes the release age privately. The constant prevalence comparator uses the refit cohort's class balance. The loader verifies the saved versioned contract and payload checksum before running the bundle. The displayed scores are a single inference example on the refit. No saved held-out case score or compatible saved behavioural or fusion estimator was found locally. Event-level alignment remains unverified. [Inference contract](../architecture/EEG_INFERENCE.md)

## Aggregate evaluation

- In its participant-grouped evaluation, the best EEG model, the Robots EPOC X random forest, achieved mean balanced accuracy of **81.7%** and mean AUROC of **0.805**. Age alone achieved 0.803 AUROC on the same folds. [EEG baseline results](EEG_BASELINE_RESULTS.md)
- Added predictive value over age was inconclusive. The combined EEG-and-age model's pooled AUROC difference over age alone was +0.011, with a 95% conditional interval from −0.107 to +0.129. [Detailed EEG evaluation](EEG_MODEL_EVALUATION.md)
- Quality-guided fusion showed no measurable advantage over equal weighting. EPOC X pooled AUROC was 0.766 versus 0.768. These are aggregate retrospective results. [Behavioural and fusion evaluation](BALLADEER_BEHAVIOURAL_AND_FUSION.md)

This local command operates independently of the portal, Astro Rescue sessions and family reports. The historical scores and research model outputs do not describe a live Astro Rescue player or provide a clinical diagnosis.
