# EEG feature extraction and validation

Phase 4.3 uses the existing [offline preprocessing and quality screen](EEG_PREPROCESSING.md). It keeps a feature row for each technically usable window, on the original channel layout and native sample rate. Internally the window array is indexed by window, channel, then feature. Tabular widths below flatten the last two axes in that order. CGX produces 493 columns from 29 channels and Emotiv produces 238 from 14. Keep condition, device model, rate and ordered channel schema together when using any matrix. [BALLADEER feature mapping](../research/DATASET_FEATURE_MAPPING.md) · [BALLADEER montage and timing](../research/BALLADEER_RESEARCH.md)

## Definitions and scientific basis

Compute a one-sided Welch PSD in µV²/Hz with 2-second periodic Hann segments, 50% within-Welch overlap, constant detrending, mean averaging, and FFT length equal to the segment length. The 4-second preprocessing windows supply three Welch segments at 0.5 Hz spacing for each supported native rate. Welch averaging reduces periodogram variance at the cost of frequency resolution. The lower delta band is particularly sensitive to short segments and the acquisition high-pass response. [Welch, 1967](https://doi.org/10.1109/TAU.1967.1161901) · [SciPy 1.15.3 Welch documentation](https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.signal.welch.html) · [BALLADEER curation preprint, Appendix A.2](https://arxiv.org/html/2611.27970v1)

| Feature family | Definition |
| --- | --- |
| Absolute band power (5) | Trapezoidal integration of the PSD in delta 1–4, theta 4–8, alpha 8–13, beta 13–30 and low gamma 30–40 Hz, in µV². Endpoints lie on the grid. Adjacent integrals share endpoints without duplicating interval area. |
| Relative band power (5) | Each absolute band divided by the sum over 1–40 Hz. Values are fractions. The upper band is limited by the preceding 40 Hz filter and device response. |
| Theta/beta (1) | Absolute theta divided by absolute beta. The constituent powers remain available. The ratio is exploratory. Interpret it in the device, electrode, age and task context. It has no diagnostic role in this pipeline. |
| Time domain (2) | Median absolute deviation from the window median in µV, and mean absolute first difference multiplied by sample rate in µV/s. These summarize amplitude dispersion and waveform variation. |
| Hjorth (3) | Activity is population variance in µV². With first and second differences multiplied by native rate at each differentiation, mobility is sqrt(variance of first derivative / activity), in s⁻¹. Complexity is derivative mobility divided by signal mobility. |
| Spectral entropy (1) | Shannon entropy of the 79 PSD bins from 1 through 40 Hz after normalizing bin values to sum to one. Divide by log(79). Zero-probability terms contribute zero. |

[Hjorth, 1970](https://doi.org/10.1016/0013-4694(70)90143-4) · [Inouye et al., 1991](https://pubmed.ncbi.nlm.nih.gov/1714811/) · [AAN theta/beta practice advisory](https://pubmed.ncbi.nlm.nih.gov/27760867/)

Quality-masked or nonfinite channels, very low activity at or below 1e-12 µV², and unsupported short windows produce missing cells. Divide only when the denominator is finite and exceeds the applicable numerical floor. Use 1e-12 in the quantity's native units for integrated power, summed PSD bins, and the Hjorth variance divisions. The final complexity division requires positive mobility. Undefined or nonfinite output uses NaN. This numerical floor is independent of the Phase 4.2 technical thresholds. The recording summary is the median of finite window values for each channel-feature cell with at least three supporting windows. Store its support count. Include a recording summary row only when at least one cell meets the rule. Overlap makes windows dependent and the three-window minimum provides no inferential guarantee.

## Grouping, local execution and output

Use the existing Python 3.12.10, NumPy 2.2.6 and SciPy 1.15.3 environment. Set `BALLADEER_DATASET_DIR` to the extracted directory outside Git or pass it as a positional argument. Default execution computes and discards participant-level matrices in memory and emits aggregate JSON to stdout. Progress goes to stderr.

~~~powershell
& .\.venv\Scripts\python.exe -B scripts/extract_balladeer_eeg_features.py --representative
& .\.venv\Scripts\python.exe -B scripts/extract_balladeer_eeg_features.py --workers 5
~~~

An optional `--output-dir` creates an isolated run directory under a supplied private path outside both the repository and the dataset. Use an existing directory with restricted access appropriate to the study. The script does not set institutional storage permissions. Each archive contains the window array, recording medians, valid window counts, condition/device/rate/channel metadata, and internal pseudonymous participant and session keys. QC metadata records each exported window's sample start and stop, usable-channel fraction, per-channel flags, finite fractions, raw peak-to-peak ranges and max steps, and recording-level counters. Archives omit outcome labels and raw EEG. The audit runs used aggregate-only mode, and the private export test used synthetic data.

Split future analyses by participant before fitting transformations or selecting features. Keep all sessions and overlapping windows for each participant in the same fold. Matrices retain missing cells and labels remain outside the extractor. Offline forward-backward preprocessing uses future samples inside a contiguous span. Prospective models would need causal preprocessing or a separately validated latency policy. [Validation strategy](VALIDATION_STRATEGY.md)

## Reproduction with future EEG hardware

Welch band powers, MAD, line length, Hjorth measures and entropy are computationally possible on a single calibrated scalp channel with adequate stable sampling and bandwidth. Relative power and ratios still inherit band limits, reference, noise floor, artifacts and electrode location. Absolute power and activity depend directly on voltage calibration and reference. Derivative metrics are also sensitive to sample rate and noise. Spectral entropy requires equivalent frequency grids and passbands for comparison. The future device must establish electrode positions, reference, gain, analog and digital passbands, usable rate, timebase and quality behavior. The published channel lists can guide exact electrode matching. A montage with fewer channels can reproduce only eligible sites, and shared electrode names alone provide no equivalence. Validate agreement on paired measurements before transfer. [Hardware requirements](SYSTEM_ARCHITECTURE.md) · [BALLADEER limitations](../research/DATASET_LIMITATIONS.md)

## Verified BALLADEER results

The representative check accounted for five unique participants, nine recordings and 4,440 usable windows. It produced 1,145,035 valid and 15,215 missing window feature cells and 2,907 valid recording feature cells with zero missing recording cells. The full run processed all 683 available EEG recordings from 156 unique participants with zero file errors. All 156 contributed a window and a recording summary in at least one stratum.

| Condition / device / rate | Participants examined / contributing | Window matrix | Window cells valid / missing | Recording matrix | Recording cells valid / missing |
| --- | ---: | ---: | ---: | ---: | ---: |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | 73 / 73 | 10,612 × 238 | 2,510,832 / 14,824 | 73 × 238 | 17,374 / 0 |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | 140 / 139 | 18,300 × 493 | 8,734,039 / 287,861 | 139 × 493 | 67,983 / 544 |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | 140 / 137 | 17,366 × 493 | 8,226,283 / 335,155 | 137 × 493 | 66,844 / 697 |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | 140 / 138 | 16,336 × 493 | 7,705,981 / 347,667 | 138 × 493 | 67,082 / 952 |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | 55 / 55 | 7,626 × 238 | 1,805,383 / 9,605 | 55 × 238 | 13,090 / 0 |
| Cognifit / Emotiv EPOC Plus / 128 Hz | 56 / 56 | 58,791 × 238 | 13,837,711 / 154,547 | 56 × 238 | 13,328 / 0 |
| Cognifit / Emotiv EPOC X / 128 Hz | 72 / 72 | 75,218 × 238 | 17,710,668 / 191,216 | 72 × 238 | 17,136 / 0 |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 256 Hz | 4 / 4 | 567 × 238 | 133,501 / 1,445 | 4 × 238 | 952 / 0 |
| Cognifit / Emotiv EPOC Plus / 256 Hz | 3 / 3 | 3,704 × 238 | 869,737 / 11,815 | 3 × 238 | 714 / 0 |

The full run computed 61,534,135 valid and 1,354,135 missing window feature cells across 208,520 usable windows. It computed 264,503 valid and 2,193 missing summary cells across 677 recordings. These totals combine cell counts across different matrix widths. The matrices themselves remain separate. The full audit reconciles to Phase 4.2's 22,618 rejected windows and 107 unavailable EEG opportunities. Six Slackline recordings had zero usable windows, with one in L1, three in L6 and two in L11. Every recording with usable windows produced a summary. Missing cells in retained rows reflect channel eligibility and undefined calculations at window level, and minimum valid-window support at recording level.

Rejected-window reasons overlap. The totals were 22,009 amplitude excursions, 14,092 amplitude steps, 3,372 flat channels and 1,007 filter-edge or short-run flags. All 30 synthetic tests passed. No real participant feature matrices were written during verification.
