"""Virtual acquisition boundary for synthetic signals and local recorded EEG."""
from dataclasses import dataclass, replace
from fractions import Fraction
from math import isfinite
from time import monotonic, sleep

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt, sosfilt_zi

from qraftnet.contracts.eeg import EEGMetadata, EEGSample
from qraftnet.eeg.preprocessing import Settings
from qraftnet.session.twin import CHANNELS, METADATA, condition_and_digitize

RATES = (128, 256, 500)


@dataclass(frozen=True)
class Hardware:
    highpass_hz: float = 0.5
    gain: float = 120
    rail_uv: float = 5000
    adc_bits: int = 10
    packet_size: int = 32
    noise_uv: float = 0
    dropout: tuple[int, int, int] | None = None
    flat: tuple[int, int, int] | None = None
    artifact: tuple[int, int, int] | None = None
    lost_packets: tuple[int, ...] = ()
    gap: tuple[int, float] | None = None
    disconnect_packet: int | None = None
    seed: int = 42


@dataclass(frozen=True)
class Packet:
    sequence: int
    scheduled_s: float
    emitted_s: float
    samples: tuple[EEGSample, ...]


def ac_couple(values, rate, cutoff, breaks):
    """Remove DC with a causal BioAmp stage that resets at missing input and clock gaps."""
    sos = butter(1, cutoff, btype="highpass", fs=rate, output="sos")
    steady_state = sosfilt_zi(sos)
    output = np.full_like(values, np.nan)
    for channel, signal in enumerate(values.T):
        finite = np.isfinite(signal)
        boundaries = np.flatnonzero(np.diff(finite)) + 1
        edges = np.unique(np.r_[0, boundaries, breaks, len(signal)])
        for start, stop in zip(edges, edges[1:]):
            if finite[start]:
                output[start:stop, channel], _ = sosfilt(sos, signal[start:stop],
                                                        zi=steady_state * signal[start])
    return output


class VirtualEEG:
    """One acquisition instance. Reconnecting starts a fresh playback epoch."""

    def __init__(self, samples, metadata: EEGMetadata, *, origin, hardware=None,
                 rate_hz=None, clock=monotonic, wait=sleep):
        if origin not in {"synthetic_test", "recorded_balladeer"}:
            raise ValueError("unsupported source provenance")
        self.source_metadata = metadata if origin == "recorded_balladeer" else None
        self.clock, self.wait = clock, wait
        self.state = "disconnected"
        self.hardware = hardware
        self.packet_size = hardware.packet_size if hardware else 32
        source = tuple(samples)
        rate = rate_hz if rate_hz is not None else metadata.rate_hz
        if not source or rate not in RATES:
            raise ValueError("empty stream or unsupported sampling rate")
        if origin == "synthetic_test" and hardware is None:
            raise ValueError("synthetic acquisition requires simulated hardware")
        if rate != metadata.rate_hz and hardware is None:
            raise ValueError("rate conversion is a derived hardware simulation")
        times = np.array([sample.timestamp_s for sample in source])
        if not np.isfinite(times).all() or np.any(np.diff(times) <= 0):
            raise ValueError("virtual input requires monotonic finite source timestamps")
        self.origin = (("balladeer_simulated_hardware" if hardware else "balladeer_lossless_replay")
                       if self.source_metadata else "synthetic_digital_twin")
        self.metadata = metadata
        self.stats = {"input_samples": len(source), "clipped_cells": 0, "detached_cells": 0}
        if hardware:
            source = self._condition(source, metadata, rate, hardware)
            self.metadata = replace(metadata, rate_hz=rate, expected_rows=None,
                                    time_origin="virtual_sample_clock")
        self.samples = source
        self.faults = set(hardware.lost_packets) if hardware else set()
        self.disconnect = hardware.disconnect_packet if hardware else None
        self.delivered = self.dropped = 0
        self.epoch = 0

    def _condition(self, source, metadata, rate, hw):
        if (not all(isfinite(x) and x > 0 for x in (hw.gain, hw.rail_uv))
                or not isfinite(hw.noise_uv) or hw.noise_uv < 0
                or not 0 < hw.highpass_hz < rate / 2
                or not 2 <= hw.adc_bits <= 16 or hw.packet_size < 1
                or any(i < 0 for i in hw.lost_packets)
                or (hw.disconnect_packet is not None and hw.disconnect_packet < 0)):
            raise ValueError("invalid hardware configuration")
        values = np.array([s.scalp_uv for s in source], dtype=float)
        timestamps = np.array([s.timestamp_s for s in source])
        elapsed = timestamps - timestamps[0]
        if rate != metadata.rate_hz:
            nominal = 1 / metadata.rate_hz
            if not np.isfinite(values).all() or np.any(np.abs(np.diff(elapsed) - nominal) > nominal * 0.2):
                raise ValueError("conversion requires contiguous, approximately uniform finite samples")
            modulus = Settings.for_device(metadata).counter_modulus
            if any((b.counter - a.counter) % modulus != 1 for a, b in zip(source, source[1:])):
                raise ValueError("conversion requires a continuous source sample counter")
            factor = Fraction(rate, metadata.rate_hz)
            values = resample_poly(values, factor.numerator, factor.denominator, axis=0, padtype="line")
            elapsed = np.arange(len(values)) / rate
        breaks = np.flatnonzero(np.diff(elapsed) > 1.5 / rate) + 1
        values = ac_couple(values, rate, hw.highpass_hz, breaks)
        rng = np.random.default_rng(hw.seed)
        values += rng.normal(0, hw.noise_uv, values.shape)
        source_missing = ~np.isfinite(values)
        for spec, transform in ((hw.dropout, lambda x: np.nan), (hw.flat, lambda x: np.where(np.isfinite(x), 0, x)),
                                (hw.artifact, lambda x: x + hw.rail_uv / hw.gain * 2)):
            if spec is not None:
                channel, start, count = spec
                if not 0 <= channel < values.shape[1] or start < 0 or count < 1:
                    raise ValueError("invalid channel fault")
                selection = values[start:start + count, channel]
                selection[:] = transform(selection)
        decoded, clipping = condition_and_digitize(values, hw.gain, hw.rail_uv, hw.adc_bits)
        reference_modulus = 128 if rate == 500 else rate
        # Preserve native packet discontinuities when the sample rate is unchanged.
        counters = [s.counter for s in source] if rate == metadata.rate_hz else np.arange(len(values))
        if hw.gap:
            start, duration = hw.gap
            if not 0 < start < len(elapsed) or not isfinite(duration) or duration <= 0:
                raise ValueError("invalid timestamp gap")
            elapsed[start:] += duration
        self.stats.update(clipped_cells=int(clipping.sum()), detached_cells=int((np.isnan(values) & ~source_missing).sum()),
                          source_missing_cells=int(source_missing.sum()))
        return tuple(EEGSample(float(t), int(counters[i]) % reference_modulus, tuple(decoded[i]),
                               (source[i].original_timestamp_s if source[i].original_timestamp_s is not None else source[i].timestamp_s)
                               if rate == metadata.rate_hz and self.source_metadata else None)
                     for i, t in enumerate(elapsed))

    def connect(self):
        if self.state == "streaming":
            raise RuntimeError("stop the active stream before connecting")
        self.state = "ready"

    def start(self, *, paced=True):
        if self.state != "ready":
            raise RuntimeError("connect before starting")
        self.epoch += 1
        self.delivered = self.dropped = 0
        self.state = "streaming"
        return self._packets(self.epoch, self.clock(), paced)

    def _packets(self, epoch, anchor, paced):
        complete = False
        try:
            for seq, start in enumerate(range(0, len(self.samples), self.packet_size)):
                if self.state != "streaming" or epoch != self.epoch:
                    return
                packet = self.samples[start:start + self.packet_size]
                scheduled = anchor + packet[-1].timestamp_s - self.samples[0].timestamp_s
                while paced and scheduled > self.clock():
                    if self.state != "streaming" or epoch != self.epoch:
                        return
                    self.wait(min(0.05, max(0, scheduled - self.clock())))
                if self.state != "streaming" or epoch != self.epoch:
                    return
                if seq == self.disconnect:
                    self.state = "failed"
                    return
                if seq in self.faults:
                    self.dropped += len(packet)
                    continue
                self.delivered += len(packet)
                yield Packet(seq, scheduled, self.clock(), packet)
            complete = True
        finally:
            if epoch == self.epoch and self.state == "streaming":
                self.state = "completed" if complete else "stopped"

    def stop(self):
        if self.state == "streaming":
            self.state = "stopped"

    def reconnect(self):
        self.stop()
        self.connect()

    def status(self):
        return {"state": self.state, "epoch": self.epoch, "origin": self.origin,
                "sample_rate_hz": self.metadata.rate_hz, "channels": self.metadata.scalp_channels,
                "units": self.metadata.units,
                "source_rate_hz": self.source_metadata.rate_hz if self.source_metadata else None,
                "expected_output_samples": len(self.samples), "received_samples": self.delivered,
                "transport_dropped_samples": self.dropped, **self.stats}


def synthetic_source(seconds, rate=128):
    if rate not in RATES or not isfinite(seconds) or not 0 < seconds <= 600:
        raise ValueError("unsupported synthetic rate or duration")
    t = np.arange(round(seconds * rate)) / rate
    phase = np.arange(len(CHANNELS)) * 0.37
    wave = sum(amplitude * np.sin(2 * np.pi * hz * t[:, None] + phase)
               for amplitude, hz in ((9, 10), (5, 6), (3, 19)))
    return (EEGSample(float(time), i % (128 if rate == 500 else rate), tuple(wave[i]))
            for i, time in enumerate(t)), replace(METADATA, rate_hz=rate)
