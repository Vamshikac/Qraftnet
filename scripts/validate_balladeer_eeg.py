"""Validate BALLADEER EEG and print aggregate results without identifiers."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError


def summarize(dataset: BalladeerDataset, representative: bool) -> tuple[dict, bool]:
    inventory = dataset.inventory()
    exclusions = defaultdict(Counter)
    for (condition, reason), count in inventory.exclusions.items():
        exclusions[condition][reason] += count
    groups = {}
    header_errors = defaultdict(Counter)
    selected = []
    available = Counter()
    selected_keys = set()
    for recording in inventory.recordings:
        try:
            metadata = dataset.metadata(recording)
        except DatasetError as error:
            header_errors[recording.condition][str(error)] += 1
            continue
        key = (recording.condition, metadata.device.value, metadata.rate_hz)
        available[key] += 1
        if representative and key in selected_keys:
            continue
        selected_keys.add(key)
        selected.append((key, recording, metadata))
    failures = sum(sum(counts.values()) for counts in header_errors.values())
    missing = {"missing_condition", "missing_session", "missing_eeg", "missing_participant_folder"}
    unexpected = sum(count for counts in exclusions.values() for reason, count in counts.items()
                     if reason not in missing)
    for key, recording, metadata in selected:
        condition, device, rate = key
        group = groups.setdefault(key, {
            "condition": condition, "device": device, "rate_hz": rate,
            "scalp_channels": metadata.scalp_channels, "clock": metadata.time_origin,
            "available": available[key], "validated": 0, "valid": 0, "rows": 0,
            "errors": Counter(), "warnings": Counter(),
        })
        result = dataset.validate(recording)
        group["validated"] += 1
        group["valid"] += result.valid
        group["rows"] += result.rows
        group["errors"].update(result.errors)
        group["warnings"].update(result.warnings)
        failures += not result.valid
    return {
        "mode": "representative_per_condition_device_rate" if representative else "full",
        "inventory_recordings": len(inventory.recordings),
        "validated_recordings": len(selected),
        "validation_failures": failures,
        "inventory_exclusions": exclusions,
        "header_errors": header_errors,
        "strata": list(groups.values()),
    }, bool(failures or unexpected or not selected)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, nargs="?", default=os.environ.get("BALLADEER_DATASET_DIR"))
    parser.add_argument("--representative", action="store_true", help="Check every header and scan one recording per stratum.")
    args = parser.parse_args()
    if args.dataset is None:
        parser.error("Provide an extracted dataset directory or set BALLADEER_DATASET_DIR.")
    try:
        report, failed = summarize(BalladeerDataset(Path(args.dataset)), args.representative)
    except DatasetError as error:
        print(json.dumps({"dataset_error": str(error)}))
        return 2
    print(json.dumps(report, indent=2))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
