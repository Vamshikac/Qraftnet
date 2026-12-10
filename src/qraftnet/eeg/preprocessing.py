"""Offline, device-aware EEG filtering and technical quality assessment."""
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
import math

import numpy as np
from scipy.signal import butter, sosfiltfilt

from qraftnet.contracts.eeg import Device, EEGMetadata, EEGSample


@dataclass(frozen=True)
class Settings:
    low_hz: float = 0.5
    high_hz: float = 40.0
    order: int = 4
    gap_s: float = 0.1
    counter_modulus: int = 128
    window_s: float = 4.0
    overlap: float = 0.5
    edge_s: float = 1.0
    flat_s: float = 1.0
    flat_step_uv: float = 0.001
    excursion_uv: float = 1000.0
    jump_uv: float = 500.0
    min_good: float = 0.8

    @classmethod
    def for_device(cls, metadata: EEGMetadata) -> "Settings":
        if metadata.device == Device.CGX_QUICK_32R and metadata.rate_hz == 500:
            return cls()
        if metadata.device in (Device.EPOC_X, Device.EPOC_PLUS) and metadata.rate_hz in (128, 256):
            return cls(gap_s=1.5 / metadata.rate_hz, counter_modulus=metadata.rate_hz)
        raise ValueError("unsupported_device_rate")

    def dimensions(self, rate: int) -> tuple[int, int, int, int]:
        if not 0 < self.low_hz < self.high_hz < rate / 2:
            raise ValueError("invalid_filter_band")
        if type(self.order) is not int or self.order < 1 or self.counter_modulus < 2:
            raise ValueError("invalid_filter_order_or_counter")
        if not all(math.isfinite(x) and x > 0 for x in
                   (self.window_s, self.gap_s, self.flat_s, self.excursion_uv, self.jump_uv)):
            raise ValueError("invalid_quality_threshold")
        if not 0 <= self.overlap < 1 or not 0 < self.min_good <= 1:
            raise ValueError("invalid_overlap_or_channel_fraction")
        if not all(math.isfinite(x) and x >= 0 for x in (self.edge_s, self.flat_step_uv)):
            raise ValueError("invalid_edge_or_flat_threshold")
        width = round(self.window_s * rate)
        step = round(width * (1 - self.overlap))
        if width < 2 or step < 1:
            raise ValueError("window_too_short")
        return width, step, math.ceil(self.edge_s * rate), max(2, math.ceil(self.flat_s * rate))


@dataclass(frozen=True)
class WindowQuality:
    start: int
    stop: int
    channels: tuple[str, ...]
    reasons: tuple[tuple[str, ...], ...]
    finite_fraction: tuple[float, ...]
    peak_to_peak_uv: tuple[float | None, ...]
    max_step_uv: tuple[float | None, ...]
    usable_channel_fraction: float
    usable: bool
    filtered_uv: np.ndarray = field(repr=False, compare=False)


@dataclass
class Coverage:
    rows: int = 0
    usable_samples: int = 0
    reasons: Counter[str] = field(default_factory=Counter)
    windows: int = 0
    usable_windows: int = 0
    channel_reasons: Counter[str] = field(default_factory=Counter)
    rejected_window_reasons: Counter[str] = field(default_factory=Counter)


def _rows(samples: Iterable[EEGSample | None], channels: int):
    bad = (math.nan,) * (channels + 2)
    for sample in samples:
        if sample is None:
            yield bad
        else:
            yield (sample.timestamp_s, sample.counter, *sample.scalp_uv)


def _runs(mask: np.ndarray):
    edges = np.flatnonzero(np.diff(mask, prepend=False, append=False))
    return zip(edges[::2], edges[1::2])


def _spans(rows, settings, coverage):
    times, counters = rows[:, 0], rows[:, 1]
    valid = np.isfinite(times) & np.isfinite(counters)
    valid &= (counters >= 0) & (counters < settings.counter_modulus) & (counters == np.floor(counters))
    coverage.reasons["invalid_sample_row"] += int(np.count_nonzero(~valid))
    for start, stop in _runs(valid):
        dt = np.diff(times[start:stop])
        increments = np.diff(counters[start:stop]) % settings.counter_modulus
        gap = dt > settings.gap_s
        reset = dt <= 0
        jump = increments != 1
        coverage.reasons["timestamp_gap"] += int(gap.sum())
        coverage.reasons["duplicate_or_backward_timestamp"] += int(reset.sum())
        coverage.reasons["counter_discontinuity"] += int(jump.sum())
        # A modular jump alone cannot distinguish dropped samples from a reset.
        coverage.reasons["candidate_missing_counter_samples"] += int((increments[increments > 1] - 1).sum())
        boundaries = [start, *(start + 1 + np.flatnonzero(gap | reset | jump)), stop]
        yield from zip(boundaries, boundaries[1:])


def _filter(raw, sos, pad, edge):
    filtered = np.full_like(raw, np.nan)
    finite = np.isfinite(raw)
    ok = np.all(finite, axis=0)
    if raw.shape[0] > pad + 1 and raw.shape[0] > 2 * edge and np.any(ok):
        stop = len(raw) - edge
        filtered[edge:stop, ok] = sosfiltfilt(sos, raw[:, ok], axis=0, padlen=pad)[edge:stop]
    for channel in np.flatnonzero(~ok):
        for start, stop in _runs(finite[:, channel]):
            if stop - start > max(pad + 1, 2 * edge):
                result = sosfiltfilt(sos, raw[start:stop, channel], padlen=pad)
                filtered[start + edge:stop - edge, channel] = result[edge:len(result) - edge]
    return filtered


def _channel_quality(raw, filtered, flat, config):
    finite = np.isfinite(raw)
    counts = finite.sum(axis=0)
    minima = np.min(raw, axis=0, where=finite, initial=np.inf)
    maxima = np.max(raw, axis=0, where=finite, initial=-np.inf)
    ranges = maxima - minima
    diffs = np.abs(np.diff(raw, axis=0))
    valid_diffs = np.isfinite(diffs)
    jumps = np.max(diffs, axis=0, where=valid_diffs, initial=-np.inf)
    flags = {
        "missing_samples": counts < len(raw),
        "flat_channel": flat,
        "amplitude_excursion": ranges >= config.excursion_uv,
        "amplitude_step": jumps >= config.jump_uv,
        "filter_edge_or_short_run": ~np.isfinite(filtered).all(axis=0) & (counts == len(raw)),
    }
    reasons = tuple(tuple(reason for reason, flags_by_channel in flags.items() if flags_by_channel[i])
                    for i in range(raw.shape[1]))
    return (
        reasons, tuple(float(x) / len(raw) for x in counts),
        tuple(float(x) if np.isfinite(x) else None for x in ranges),
        tuple(float(x) if np.isfinite(x) else None for x in jumps),
    )


def assess(samples: Iterable[EEGSample | None], metadata: EEGMetadata, settings: Settings,
           coverage: Coverage) -> Iterator[WindowQuality]:
    """Yield fixed native-rate windows with raw QC and masked filtered samples."""
    rate = metadata.rate_hz
    width, step, edge, flat_width = settings.dimensions(rate)
    channels = metadata.scalp_channels
    rows = np.fromiter(_rows(samples, len(channels)), dtype=np.dtype((np.float64, len(channels) + 2)))
    coverage.rows = len(rows)
    sos = butter(settings.order, (settings.low_hz, settings.high_hz), btype="bandpass", fs=rate, output="sos")
    pad = 3 * (2 * len(sos) + 1)
    for start, stop in _spans(rows, settings, coverage):
        length = stop - start
        if length < width:
            coverage.reasons["short_span_samples"] += int(length)
            continue
        raw = rows[start:stop, 2:]
        filtered = _filter(raw, sos, pad, edge)
        changes = np.abs(np.diff(raw, axis=0))
        indices = np.arange(1, length)[:, None]
        last_change = np.maximum.accumulate(np.where(changes <= settings.flat_step_uv, 0, indices), axis=0)
        flat_end = (indices - last_change + 1) >= flat_width
        covered_until = 0
        for left in range(0, length - width + 1, step):
            right = left + width
            flat = np.any(flat_end[left + flat_width - 2:right - 1], axis=0)
            window = filtered[left:right].copy()
            reasons, finite, ranges, jumps = _channel_quality(raw[left:right], window, flat, settings)
            good = np.array([not flags for flags in reasons])
            window[:, ~good] = np.nan
            fraction = float(good.mean())
            usable = fraction >= settings.min_good
            coverage.windows += 1
            coverage.channel_reasons.update(reason for flags in reasons for reason in flags)
            if usable:
                coverage.usable_windows += 1
                coverage.usable_samples += right - max(covered_until, left)
                covered_until = right
            else:
                coverage.rejected_window_reasons.update({reason for flags in reasons for reason in flags})
            yield WindowQuality(int(start + left), int(start + right), channels, reasons,
                                finite, ranges, jumps, fraction, usable, window)
        coverage.reasons["trailing_samples"] += int((length - width) % step)
