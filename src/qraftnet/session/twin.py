"""Deterministic virtual headband, amplifier and Arduino transport."""
from dataclasses import replace

import numpy as np

from qraftnet.contracts.eeg import Device, EEGMetadata, EEGSample
from qraftnet.eeg.features import FEATURES, extract_window
from qraftnet.eeg.preprocessing import Coverage, Settings, assess

RATE = 128
WINDOW_S = 8
CHANNELS = ("Fp1", "Fp2", "O1", "O2")
# Device profile supplies existing digital filter settings only. This is a custom
# synthetic montage and never enters the saved BALLADEER inference boundary.
METADATA = EEGMetadata(Device.EPOC_X, RATE, CHANNELS, (), 4, None, "simulation_clock")
SETTINGS = replace(Settings.for_device(METADATA), overlap=0.75)


def condition_and_digitize(volts, gain=120, rail=5000, adc_bits=10):
    """Simulate BioAmp gain/rails and Arduino ADC round trip in microvolts."""
    adc_max = (1 << adc_bits) - 1
    amplified = gain * volts
    clipping = np.abs(amplified) > rail
    digitized = np.round((np.clip(amplified, -rail, rail) / rail + 1) * adc_max / 2)
    decoded = ((digitized / adc_max) * 2 - 1) * rail / gain
    decoded[clipping] = np.nan
    return decoded, clipping

def simulate(start_ms, seconds=WINDOW_S, *, seed=42, faults=False, fault_index=0):
    """Return decoded samples and stage diagnostics on the session clock."""
    count = round(seconds * RATE)
    rng = np.random.default_rng(np.random.SeedSequence([seed, round(start_ms)]))
    t = start_ms / 1000 + np.arange(count) / RATE
    phases = np.arange(len(CHANNELS))[None, :] * 0.37
    x = t[:, None] * (2 * np.pi)
    # Headband: synthetic spectral mix, contact noise, optional detached electrode.
    volts = (9 * np.sin(10 * x + phases) + 5 * np.sin(6 * x + phases)
             + 3 * np.sin(19 * x + phases) + rng.normal(0, 1.1, (count, len(CHANNELS))))
    block = fault_index
    scenario = ("nominal", "packet_loss", "amplifier_clipping", "electrode_dropout")[block % 4] if faults else "nominal"
    if scenario == "electrode_dropout":
        volts[count // 8:7 * count // 8, :2] = np.nan
    # BioAmp: gain, rails, saturation flag. Arduino: ADC and packet counters.
    if scenario == "amplifier_clipping":
        volts[count // 4:3 * count // 4] *= 12
    decoded, clipping = condition_and_digitize(volts)
    keep = np.ones(count, dtype=bool)
    if scenario == "packet_loss":
        for packet in range(3, (count + 31) // 32, 5):
            keep[packet * 32:(packet + 1) * 32] = False
    decoded[~keep] = np.nan
    stream = [EEGSample(float(t[i]), i % RATE, tuple(decoded[i])) for i in range(count) if keep[i]]
    flags = {
        "origin": "synthetic_digital_twin", "scenario": scenario, "start_ms": start_ms,
        "expected_samples": count, "received_samples": int(keep.sum()),
        "packet_loss_fraction": float((~keep).mean()),
        "detached_channel_cell_fraction": float(np.isnan(volts).mean()),
        "saturated_cell_fraction": float(clipping.mean()),
        "trace_uv": [float(x) if np.isfinite(x) else None for x in decoded[::4, 0]],
    }
    return stream, flags


def observe_eeg(start_ms, seconds=WINDOW_S, **kwargs):
    samples, report = simulate(start_ms, seconds, **kwargs)
    coverage = Coverage()
    features = [extract_window(window, RATE) for window in assess(samples, METADATA, SETTINGS, coverage)
                if window.usable]
    wanted = ("theta_relative_power", "alpha_relative_power", "beta_relative_power", "theta_beta_ratio")
    for name in wanted:
        values = np.array([window[:, FEATURES.index(name)] for window in features]).ravel()
        finite = values[np.isfinite(values)]
        report[name] = float(np.median(finite)) if finite.size else None
    report["usable_fraction"] = coverage.usable_samples / report["expected_samples"]
    report["usable_windows"] = coverage.usable_windows
    report["window_flags"] = dict(coverage.rejected_window_reasons)
    return report
