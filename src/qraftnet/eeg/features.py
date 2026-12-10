"""Channel-wise EEG features for native-rate, quality-screened windows."""
from dataclasses import dataclass
import numpy as np
from scipy.signal import welch

BANDS = (
    ("delta", 1, 4), ("theta", 4, 8), ("alpha", 8, 13),
    ("beta", 13, 30), ("low_gamma", 30, 40),
)
FEATURES = (
    *(f"{name}_power_uv2" for name, _, _ in BANDS),
    *(f"{name}_relative_power" for name, _, _ in BANDS),
    "theta_beta_ratio", "mad_uv", "line_length_uv_per_s", "hjorth_activity_uv2",
    "hjorth_mobility_per_s", "hjorth_complexity", "spectral_entropy",
)
WELCH_SEGMENT_SECONDS = 2
MIN_POWER = 1e-12


def _ratio(numerator, denominator, minimum=0.0):
    return np.divide(numerator, denominator, out=np.full_like(numerator, np.nan),
                     where=np.isfinite(denominator) & (denominator > minimum))


def extract_window(window, rate_hz: int) -> np.ndarray:
    """Return [native channel, feature], with NaN for unavailable cells."""
    data = window.filtered_uv
    values = np.full((len(window.channels), len(FEATURES)), np.nan)
    if not window.usable or len(data) < 2 * rate_hz or rate_hz <= 80:
        return values
    eligible = np.isfinite(data).all(axis=0) & np.array([not flags for flags in window.reasons])
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        eligible &= np.var(data, axis=0) > MIN_POWER
        if not eligible.any():
            return values
        signal = data[:, eligible]
        segment = WELCH_SEGMENT_SECONDS * rate_hz
        frequencies, density = welch(signal, fs=rate_hz, window="hann", nperseg=segment,
                                    noverlap=segment // 2, nfft=segment, detrend="constant",
                                    return_onesided=True, scaling="density", average="mean", axis=0)
        powers = np.array([
            np.trapezoid(density[(frequencies >= low) & (frequencies <= high)], dx=0.5, axis=0)
            for _, low, high in BANDS
        ])
        total = powers.sum(axis=0)
        relative = _ratio(powers, total, MIN_POWER)
        theta_beta = _ratio(powers[1], powers[3], MIN_POWER)
        median = np.median(signal, axis=0)
        mad = np.median(np.abs(signal - median), axis=0)
        first = np.diff(signal, axis=0) * rate_hz
        second = np.diff(first, axis=0) * rate_hz
        activity = np.var(signal, axis=0)
        derivative_variance = np.var(first, axis=0)
        mobility = np.sqrt(_ratio(derivative_variance, activity, MIN_POWER))
        second_mobility = np.sqrt(_ratio(np.var(second, axis=0), derivative_variance, MIN_POWER))
        complexity = _ratio(second_mobility, mobility)
        bins = density[(frequencies >= 1) & (frequencies <= 40)]
        probability = _ratio(bins, bins.sum(axis=0), MIN_POWER)
        log = np.log(probability, out=np.zeros_like(probability), where=probability > 0)
        entropy = np.clip(-(probability * log).sum(axis=0) / np.log(len(bins)), 0, 1)
        columns = np.vstack([powers, relative, theta_beta, mad, np.mean(np.abs(first), axis=0),
                             activity, mobility, complexity, entropy]).T
        values[eligible] = np.where(np.isfinite(columns), columns, np.nan)
    return values


@dataclass(frozen=True)
class RecordingFeatures:
    median: np.ndarray
    valid_window_counts: np.ndarray


def aggregate_recording(windows: np.ndarray, min_windows: int = 3) -> RecordingFeatures:
    """Summarize each channel and feature over its valid windows."""
    if windows.ndim != 3 or min_windows < 1:
        raise ValueError("expected_window_channel_feature_array")
    finite = np.isfinite(windows)
    counts = finite.sum(axis=0)
    median = np.full(counts.shape, np.nan)
    enough = counts >= min_windows
    if enough.any():
        selected = windows[:, enough]
        median[enough] = np.nanmedian(np.where(np.isfinite(selected), selected, np.nan), axis=0)
    return RecordingFeatures(median, counts)
