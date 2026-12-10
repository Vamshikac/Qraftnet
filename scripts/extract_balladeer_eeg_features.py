"""Extract BALLADEER EEG features and report aggregate matrix statistics."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

import numpy as np
import scipy

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from qraftnet.eeg.features import FEATURES, aggregate_recording, extract_window
from qraftnet.eeg.preprocessing import Coverage, Settings, assess
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError

MIN_WINDOWS = 3


def inspect(job):
    root, recording, metadata, destination, recording_only = job
    dataset = BalladeerDataset(root)
    coverage = Coverage()
    settings = Settings.for_device(metadata)
    windows, quality = [], []
    try:
        for window in assess(dataset.quality_samples(recording), metadata, settings, coverage):
            if window.usable:
                windows.append(extract_window(window, metadata.rate_hz))
                if destination is not None and not recording_only:
                    quality.append((window.start, window.stop, window.usable_channel_fraction,
                                    window.reasons, window.finite_fraction,
                                    window.peak_to_peak_uv, window.max_step_uv))
    except DatasetError as error:
        return None, str(error)

    matrix = np.asarray(windows) if windows else np.empty((0, len(metadata.scalp_channels), len(FEATURES)))
    summary = aggregate_recording(matrix, MIN_WINDOWS)
    has_summary = bool(np.isfinite(summary.median).any())
    width = summary.median.size
    counts = Counter(
        recordings=1, window_rows=len(matrix), recording_rows=int(has_summary),
        window_valid_cells=int(np.isfinite(matrix).sum()),
        recording_valid_cells=int(np.isfinite(summary.median).sum()),
        window_missing_cells=int(matrix.size - np.isfinite(matrix).sum()),
        recording_missing_cells=int(width - np.isfinite(summary.median).sum()) if has_summary else 0,
        rejected_windows=coverage.windows - coverage.usable_windows,
    )
    reasons = Counter()
    if not has_summary:
        reason = ("no_usable_windows" if not len(matrix)
                  else "insufficient_usable_windows" if len(matrix) < MIN_WINDOWS
                  else "insufficient_valid_feature_support")
        reasons[reason] += 1
    if destination is not None and len(matrix):
        try:
            export(destination, recording, metadata, settings, matrix, quality, summary, coverage, has_summary, recording_only)
        except OSError:
            return None, "feature_export_failed"
    return (counts, reasons, coverage.channel_reasons, coverage.rejected_window_reasons), None


def export(destination, recording, metadata, settings, matrix, quality, summary, coverage, has_summary, recording_only):
    # The directory is private to this run. Publish each archive only after it closes.
    final = destination / f"{uuid4().hex}.npz"
    pending = final.with_suffix(".partial")
    provenance = {
        "schema": 1, "participant": recording.participant.key, "session": recording.session_key,
        "condition": recording.condition, "metadata": asdict(metadata),
        "settings": asdict(settings), "features": FEATURES, "minimum_windows": MIN_WINDOWS,
        "recording_row_eligible": has_summary,
        "numpy_version": np.__version__, "scipy_version": scipy.__version__,
    }
    try:
        with pending.open("xb") as handle:
            payload = {
                "recording_median": summary.median,
                "valid_window_counts": summary.valid_window_counts,
                "recording_qc": np.asarray(json.dumps(asdict_coverage(coverage))),
                "metadata": np.asarray(json.dumps(provenance)),
            }
            if not recording_only:
                payload["windows"] = matrix
                payload["window_qc"] = np.asarray(json.dumps(quality, allow_nan=False))
            np.savez_compressed(handle, **payload)
        pending.rename(final)
    finally:
        pending.unlink(missing_ok=True)


def asdict_coverage(coverage):
    return {key: dict(value) if isinstance(value, Counter) else value
            for key, value in vars(coverage).items()}


def output_directory(path, root):
    if path is None:
        return None
    parent = path.resolve()
    if parent.is_relative_to(REPO_ROOT) or parent.is_relative_to(root):
        raise DatasetError("output_must_be_outside_repository_and_dataset")
    destination = parent / f"qraftnet-eeg-{uuid4().hex}"
    destination.mkdir(mode=0o700, parents=True)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", type=Path, default=os.environ.get("BALLADEER_DATASET_DIR"))
    parser.add_argument("--representative", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--output-dir", type=Path, help="Optional private export location outside the repository and dataset.")
    parser.add_argument("--recording-only", action="store_true", help="Export recording summaries and QC only.")
    args = parser.parse_args()
    if args.recording_only and args.output_dir is None:
        parser.error("--recording-only requires --output-dir.")
    if args.dataset is None or args.workers < 1:
        parser.error("Provide a dataset and a positive worker count.")
    errors = defaultdict(Counter)
    strata = {}
    jobs, keys = [], []
    try:
        dataset = BalladeerDataset(Path(args.dataset))
        inventory = dataset.inventory()
        destination = output_directory(args.output_dir, dataset.root)
        for recording in inventory.recordings:
            try:
                metadata = dataset.metadata(recording)
            except DatasetError as error:
                errors[recording.condition][str(error)] += 1
                continue
            key = (recording.condition, metadata.device, metadata.rate_hz, metadata.scalp_channels)
            if key in strata and args.representative:
                continue
            strata.setdefault(key, (Counter(), Counter(), Counter(), Counter(), set(), set(), set()))
            jobs.append((dataset.root, recording, metadata, destination, args.recording_only))
            keys.append(key)
    except (DatasetError, OSError) as error:
        print(json.dumps({"error": str(error) if isinstance(error, DatasetError) else "output_unavailable"}))
        return 2

    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i, (key, job, result) in enumerate(zip(keys, jobs, pool.map(inspect, jobs)), 1):
            stats, error = result
            if error:
                errors[key[0]][error] += 1
            else:
                counts, reasons, channel_flags, window_flags, seen, window_people, record_people = strata[key]
                for target, source in zip((counts, reasons, channel_flags, window_flags), stats):
                    target.update(source)
                subject = job[1].participant.key
                seen.add(subject)
                if stats[0]["window_rows"]:
                    window_people.add(subject)
                if stats[0]["recording_rows"]:
                    record_people.add(subject)
            if i % 50 == 0:
                print(f"Processed {i}/{len(jobs)} recordings", file=sys.stderr, flush=True)

    report = []
    for (condition, device, rate, channels), (counts, reasons, channel_flags, window_flags,
                                             seen, window_people, record_people) in strata.items():
        width = len(channels) * len(FEATURES)
        report.append({
            "condition": condition, "device": device, "rate_hz": rate, "channels": channels,
            "window_matrix_shape": [counts["window_rows"], width],
            "recording_matrix_shape": [counts["recording_rows"], width],
            "participants_examined": len(seen), "window_participants": len(window_people),
            "recording_participants": len(record_people), "counts": counts,
            "recording_exclusions": reasons, "channel_qc_flags": channel_flags,
            "rejected_window_reasons": window_flags,
        })
    print(json.dumps({
        "mode": "representative" if args.representative else "full",
        "scheduled_recordings": len(jobs), "features": FEATURES, "private_export": destination is not None,
        "unique_participants_examined": len(set().union(*(entry[4] for entry in strata.values()))),
        "unique_window_participants": len(set().union(*(entry[5] for entry in strata.values()))),
        "unique_recording_participants": len(set().union(*(entry[6] for entry in strata.values()))),
        "inventory_exclusions": {f"{k[0]} | {k[1]}": v for k, v in inventory.exclusions.items()},
        "errors": errors, "strata": report,
    }, indent=2))
    return int(bool(errors) or not jobs)


if __name__ == "__main__":
    sys.exit(main())
