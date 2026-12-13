"""Demonstrate virtual EEG acquisition with aggregate-only local output."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from qraftnet.eeg.features import FEATURES, aggregate_recording, extract_window
from qraftnet.eeg.inference import (
    STRATUM, load_research_bundle, summarize_completed_recording,
)
from qraftnet.eeg.preprocessing import Coverage, Settings, assess
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError
from qraftnet.session.virtual_eeg import Hardware, RATES, VirtualEEG, synthetic_source


def describe(twin, condition=None, *, paced=False, bundle=None):
    twin.connect()
    samples = [sample for packet in twin.start(paced=paced) for sample in packet.samples]
    status = twin.status()
    report = {"acquisition": status, "inference": "withheld_incompatible_acquisition"}
    if twin.hardware is not None:
        report["simulated_hardware"] = asdict(twin.hardware)
    metadata = twin.metadata
    compatible = (twin.origin == "balladeer_lossless_replay" and status["state"] == "completed"
                  and len(samples) == metadata.expected_rows
                  and (condition, metadata.device, metadata.rate_hz, metadata.scalp_channels) == STRATUM)
    if compatible:
        recording = summarize_completed_recording(samples, metadata, condition=condition, origin=twin.origin)
        report["quality"] = asdict(recording.quality) | {"observed_coverage": recording.quality.coverage}
        summary = recording.summary
        report["inference"] = "compatible_completed_replay_bundle_not_supplied"
        if bundle:
            result = load_research_bundle(bundle, trusted_local=True).predict(recording)
            report["inference"] = {"status": "scored_privately" if result.eeg_probability is not None else "withheld",
                                   "withheld_reasons": result.withheld_reasons}
    else:
        coverage = Coverage()
        settings = (Settings.for_device(metadata) if twin.origin == "balladeer_lossless_replay"
                    else Settings(gap_s=1.5 / metadata.rate_hz,
                                  counter_modulus=128 if metadata.rate_hz == 500 else metadata.rate_hz))
        windows = [extract_window(window, metadata.rate_hz)
                   for window in assess(iter(samples), metadata, settings, coverage) if window.usable]
        matrix = np.asarray(windows).reshape(-1, len(metadata.scalp_channels), len(FEATURES))
        summary = aggregate_recording(matrix)
        report["quality"] = {key: dict(value) if isinstance(value, dict) else value
                             for key, value in vars(coverage).items()}
    usable = report["quality"]["usable_samples"]
    report["quality"]["expected_coverage"] = usable / status["expected_output_samples"]
    report["features"] = {"shape": summary.median.shape, "finite_cells": int(np.isfinite(summary.median).sum()),
                          "total_cells": int(summary.median.size)}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("synthetic", "lossless", "hardware-replay"), default="synthetic")
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--recording", type=Path, help="Optional exact original CSV within the dataset")
    parser.add_argument("--seconds", type=float, default=16, help="Synthetic duration")
    parser.add_argument("--rate", type=int, choices=RATES, help="Virtual output rate")
    parser.add_argument("--paced", action="store_true")
    parser.add_argument("--highpass-hz", type=float, default=0.5)
    parser.add_argument("--gain", type=float, default=120)
    parser.add_argument("--rail-uv", type=float, default=5000)
    parser.add_argument("--noise-uv", type=float, default=0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dropout", type=int, nargs=3, metavar=("CHANNEL", "START", "COUNT"))
    parser.add_argument("--flat", type=int, nargs=3, metavar=("CHANNEL", "START", "COUNT"))
    parser.add_argument("--artifact", type=int, nargs=3, metavar=("CHANNEL", "START", "COUNT"))
    parser.add_argument("--drop-packet", type=int, action="append", default=[])
    parser.add_argument("--gap", type=float, nargs=2, metavar=("START_SAMPLE", "SECONDS"))
    parser.add_argument("--disconnect-packet", type=int)
    parser.add_argument("--trusted-bundle", type=Path, help="Explicitly trusted private Phase 4.6 bundle")
    args = parser.parse_args()
    if args.trusted_bundle and args.mode != "lossless":
        parser.error("only lossless replay may use the private Phase 4.6 inference bundle")
    if args.mode == "lossless" and (args.rate or args.noise_uv or args.dropout or args.flat or args.artifact
                                    or args.drop_packet or args.gap or args.disconnect_packet is not None
                                    or args.highpass_hz != 0.5 or args.gain != 120 or args.rail_uv != 5000):
        parser.error("lossless replay does not accept hardware or conversion settings")
    if args.gap and not args.gap[0].is_integer():
        parser.error("timestamp gap needs an integer sample index")
    condition = None
    try:
        if args.mode == "synthetic":
            if args.dataset or args.recording:
                parser.error("synthetic mode does not take a recorded input")
            source, metadata = synthetic_source(args.seconds, args.rate or 128)
            origin = "synthetic_test"
        else:
            if not args.dataset:
                parser.error("recorded replay requires the original external dataset root")
            dataset = BalladeerDataset(args.dataset)
            if args.recording:
                choices = (r for r in dataset.inventory().recordings if r.path == args.recording.resolve())
            else:
                choices = (r for r in dataset.inventory().recordings
                           if (r.condition, r.device) == STRATUM[:2])
            recording = next(choices, None)
            if recording is None:
                raise ValueError("recording unavailable")
            metadata, condition = dataset.metadata(recording), recording.condition
            source, origin = dataset.samples(recording), "recorded_balladeer"
        hardware = None if args.mode == "lossless" else Hardware(
            highpass_hz=args.highpass_hz, gain=args.gain, rail_uv=args.rail_uv, noise_uv=args.noise_uv,
            dropout=tuple(args.dropout) if args.dropout else None, flat=tuple(args.flat) if args.flat else None,
            artifact=tuple(args.artifact) if args.artifact else None, lost_packets=tuple(args.drop_packet),
            gap=(int(args.gap[0]), args.gap[1]) if args.gap else None,
            disconnect_packet=args.disconnect_packet, seed=args.seed,
        )
        twin = VirtualEEG(source, metadata, origin=origin, hardware=hardware, rate_hz=args.rate)
        report = describe(twin, condition, paced=args.paced, bundle=args.trusted_bundle)
    except (DatasetError, OSError, ValueError) as exc:
        parser.exit(1, f"Virtual EEG demo failed ({type(exc).__name__}). Check inputs and compatibility.\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
