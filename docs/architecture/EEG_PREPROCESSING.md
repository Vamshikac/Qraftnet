# Offline EEG preprocessing and window quality

Phase 4.2 runs on the read-only BALLADEER adapter and preserves device, channel order, microvolt units, and native sample rate. A valid window is eligible under this technical screen. Neural interpretability and biological artifact attribution require separate validation.

## Filter and timing choices

Use an offline Butterworth band-pass with 0.5–40 Hz critical frequencies, SciPy design order 4, and second-order sections applied forward and backward. The band follows the BALLADEER curation preprint. Band-pass transformation and two passes change effective order and edge attenuation. In particular, forward-backward amplitude at a Butterworth critical frequency is about −6 dB. This configuration reduces slow drift and attenuates frequencies above 40 Hz. It provides no narrowband mains guarantee. Keep the recorded reference and native rate because device reference equivalence and resampling requirements remain open. [BALLADEER curation preprint, Section 2.2](https://arxiv.org/html/2611.27970v1#S2.SS2) · [SciPy Butterworth design](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.butter.html) · [SciPy forward-backward SOS](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html)

| Device | Native rates | Timestamp boundary | Counter convention |
| --- | --- | --- | --- |
| CGX Quick-32r | 500 Hz | >100 ms | Wrap modulo 128 |
| Emotiv EPOC X and Plus | 128 or 256 Hz | >1.5 nominal sample periods | Wrap modulo native rate |

Split at every applicable timestamp gap, repeated or backward timestamp, nonsequential counter, or undecodable row. CGX transport is bursty, so the counter plus a long transport-gap guard supplies boundaries. Short concealed gaps and complete unseen counter wraps remain possible. Modular skips provide candidate missing counts, which resets can inflate. A missing scalp cell breaks filtering for that channel alone. No sample interpolation is performed. Use odd padding of `3 × (2 × SOS sections + 1)` samples, and mask the first and last second of each filtered run as a conservative configurable edge guard. Very short runs remain masked. Gap handling preserves separate native sample-index ranges. These ranges provide no evidence of inter-stream synchronization. [Phase 2 timing checks](../research/BALLADEER_RESEARCH.md)

## Window and channel screen

Use fixed 4-second native-rate windows and 50% overlap, anchored at each contiguous span start. Convert duration and hop to nearest integer sample lengths and discard incomplete windows. The preprint used 4-second temporal QC windows with 50% overlap. The following engineering thresholds are label-independent defaults for review. They are neither population norms nor fitted estimates.

| Indicator | Default rule |
| --- | --- |
| Finite fraction | Flag channel if any raw sample is missing or nonfinite in the window. |
| Flat run | Flag at least one second of consecutive finite samples with changes ≤0.001 µV. |
| Amplitude excursion | Flag a raw peak-to-peak range ≥1,000 µV in the window. |
| Amplitude step | Flag any absolute adjacent finite sample change ≥500 µV in the window. |
| Filter validity | Flag a raw-complete channel if filtered values are unavailable anywhere in the window. |
| Window eligibility | Require at least 80% of channels with no flags. A rejected window retains reason codes. Ineligible channels are masked in returned window arrays. |

Coverage is the union of usable window sample indices divided by observed CSV rows. It excludes missing rows that cannot be counted from the file, and counts overlapping sample indices once. Short spans and incomplete tails are reported in sample counts independently of rejected complete windows. Channel reason counts count channel–window occurrences. Rejection reasons count reason–window occurrences, so totals can exceed the number of rejected windows. Whole-recording unreadable input is a coded error. Recordings with zero eligible windows remain in coverage reports.

Thresholds are sensitivity choices and can miss ocular, muscle, motion or mains interference. Forward-backward filtering uses future samples within a span and can spread the effect of large artifacts beyond the flagged window. A one-second edge guard is a screening choice, with no guarantee that all transients have decayed. Future work should measure guard sensitivity and artifact spillover and define causal or leakage-safe processing for forecasting. Preserve window masks for review.

## Run the audit

Use Python 3.12.10 and install the pinned [EEG requirements](../../requirements/eeg.txt) into the existing environment. Pip 25.0.1 was bootstrapped to install the packages.

~~~powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements/eeg.txt
& .\.venv\Scripts\python.exe -B scripts/assess_balladeer_eeg.py --representative
& .\.venv\Scripts\python.exe -B scripts/assess_balladeer_eeg.py --workers 5
~~~

Set `BALLADEER_DATASET_DIR` to the extracted dataset outside the repository or pass the directory as a positional argument. The CLI emits aggregate JSON, never exports processed signals, and accepts overrides for filter frequencies and order, gap threshold, window length and overlap, edge guard, flat-run duration and tolerance, amplitude range and step limits, and minimum usable channel fraction. Each report includes the effective settings by stratum.

## Full-corpus verification

All 683 recording files were assessed read-only with the documented defaults, with zero recording read or header errors. The inventory separately reported 107 missing EEG opportunities. Of 231,138 complete windows, 208,520 passed and 22,618 were rejected. 677 recordings had usable windows. Six Slackline recordings had no eligible window. The usable-window union covered 96,495,312 of 108,768,505 observed sample rows (88.72%). The pooled sample denominator weights recordings by native rate and length.

| Condition / device / rate | Recordings with usable windows | Usable | Rejected | Observed sample coverage |
| --- | ---: | ---: | ---: | ---: |
| AttentionRobotsDesktop / Emotiv EPOC X / 128 Hz | 73/73 | 10,612 | 356 | 96.65% |
| SlacklineLvl1 / CGX Quick-32r / 500 Hz | 139/140 | 18,300 | 2,879 | 88.85% |
| SlacklineLvl6 / CGX Quick-32r / 500 Hz | 137/140 | 17,366 | 3,810 | 85.22% |
| SlacklineLvl11 / CGX Quick-32r / 500 Hz | 138/140 | 16,336 | 5,422 | 78.94% |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 128 Hz | 55/55 | 7,626 | 291 | 96.72% |
| Cognifit / Emotiv EPOC Plus / 128 Hz | 56/56 | 58,791 | 4,990 | 94.00% |
| Cognifit / Emotiv EPOC X / 128 Hz | 72/72 | 75,218 | 4,817 | 95.46% |
| AttentionRobotsDesktop / Emotiv EPOC Plus / 256 Hz | 4/4 | 567 | 15 | 97.28% |
| Cognifit / Emotiv EPOC Plus / 256 Hz | 3/3 | 3,704 | 38 | 99.29% |

Rejected windows carried the following overlapping reason counts.

| Reason | Rejected windows carrying reason |
| --- | ---: |
| Amplitude excursion | 22,009 |
| Amplitude step | 14,092 |
| Flat channel | 3,372 |
| Filter edge or short run | 1,007 |

The audit observed 107 timestamp gaps and 86 counter discontinuities. These indicators can describe the same boundary. Modular jumps suggested 6,940 potentially missing samples. 5,297 samples were in spans too short for any complete window, and 259,360 were in incomplete tails. The scan found zero undecodable sample rows. The synthetic suite passed 24 tests, including the original loader tests. A representative run across all nine strata independently completed with 4,440 usable and 322 rejected windows.
