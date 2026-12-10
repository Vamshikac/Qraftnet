"""Run offline EEG quality assessment and emit aggregate JSON only."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qraftnet.eeg.preprocessing import Coverage, Settings, assess
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError


def inspect(job):
    root, recording, metadata, settings = job
    coverage = Coverage()
    try:
        dataset = BalladeerDataset(root)
        for _ in assess(dataset.quality_samples(recording), metadata, settings, coverage):
            pass
    except DatasetError as error:
        return Coverage(), str(error)
    return coverage, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", default=os.environ.get("BALLADEER_DATASET_DIR"), type=Path)
    parser.add_argument("--representative", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    for option in ("low-hz", "high-hz", "gap-s", "window-s", "overlap", "edge-s", "flat-s",
                   "flat-step-uv", "excursion-uv", "jump-uv", "min-good"):
        parser.add_argument("--" + option, type=float)
    parser.add_argument("--order", type=int)
    args = parser.parse_args()
    if args.dataset is None or args.workers < 1:
        parser.error("Provide a dataset directory and a positive worker count.")
    overrides = {name: getattr(args, name) for name in asdict(Settings())
                 if getattr(args, name, None) is not None}
    failures = defaultdict(Counter)
    groups = {}
    jobs, keys = [], []
    num_headers = 0
    try:
        dataset = BalladeerDataset(Path(args.dataset))
        inventory = dataset.inventory()
        for recording in inventory.recordings:
            try:
                metadata = dataset.metadata(recording)
                num_headers += 1
            except DatasetError as error:
                failures[recording.condition][str(error)] += 1
                continue
            key = f"{recording.condition} | {metadata.device} | {metadata.rate_hz} Hz"
            if key not in groups:
                settings = replace(Settings.for_device(metadata), **overrides)
                settings.dimensions(metadata.rate_hz)
                groups[key] = {"settings": asdict(settings), "counts": Counter(),
                               "sample_and_boundary_reasons": Counter(), "channel_reasons": Counter(),
                               "rejected_window_reasons": Counter()}
            elif args.representative:
                continue
            settings = Settings(**groups[key]["settings"])
            jobs.append((dataset.root, recording, metadata, settings))
            keys.append(key)
    except (DatasetError, ValueError) as error:
        print(json.dumps({"configuration_error": str(error)}))
        return 2

    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for index, (key, (result, error)) in enumerate(zip(keys, pool.map(inspect, jobs)), 1):
            group = groups[key]
            if error:
                failures[key][error] += 1
                continue
            group["counts"].update(
                recordings=1, recordings_with_usable_windows=int(result.usable_windows > 0),
                sample_rows=result.rows, usable_samples=result.usable_samples, windows=result.windows,
                usable_windows=result.usable_windows, rejected_windows=result.windows - result.usable_windows)
            group["sample_and_boundary_reasons"].update(result.reasons)
            group["channel_reasons"].update(result.channel_reasons)
            group["rejected_window_reasons"].update(result.rejected_window_reasons)
            if not result.usable_windows:
                reason = "no_complete_windows" if not result.windows else "all_windows_rejected"
                group["sample_and_boundary_reasons"][reason] += 1
            if index % 50 == 0:
                print(f"Processed {index}/{len(jobs)} recordings", file=sys.stderr, flush=True)
    for group in groups.values():
        counts = group["counts"]
        group["sample_coverage"] = counts["usable_samples"] / counts["sample_rows"] if counts["sample_rows"] else None
    print(json.dumps({
        "mode": "representative" if args.representative else "full",
        "recognized_headers": num_headers, "scheduled_recordings": len(jobs),
        "inventory_exclusions": {f"{condition} | {reason}": count for (condition, reason), count in inventory.exclusions.items()},
        "recording_errors": failures,
        "strata": groups,
    }, indent=2))
    return int(bool(failures) or not jobs)


if __name__ == "__main__":
    sys.exit(main())
