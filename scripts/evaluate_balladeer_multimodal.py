"""Evaluate retrospective BALLADEER Robots models and emit aggregate results."""

from collections import Counter
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from balladeer_multimodal_data import prepare_eeg_features, read_behaviour
from qraftnet.ingestion.balladeer import DatasetError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--phase", choices=("behaviour", "prepare-eeg", "fusion", "all"), default="all")
    parser.add_argument("--feature-dir", type=Path)
    parser.add_argument("--private-output", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    if args.phase == "prepare-eeg" and (args.private_output is None or args.workers < 1):
        parser.error("prepare-eeg requires a private output parent and a positive worker count")
    if args.phase in ("fusion", "all") and args.feature_dir is None:
        parser.error("fusion and all require a private feature directory")
    try:
        rows, audit = read_behaviour(args.dataset)
        if args.phase == "prepare-eeg":
            directory, count, errors = prepare_eeg_features(args.dataset, args.private_output, args.workers, rows)
            print(json.dumps({"scheduled": count, "errors": errors, "archive_count": len(list(directory.glob("*.npz"))),
                              "private_feature_dir": str(directory)}, indent=2))
            return int(bool(errors) or count == 0)
        from threadpoolctl import threadpool_limits
        from balladeer_multimodal_report import behaviour_report, fusion_report

        report = {"behaviour_audit": audit, "source": "BALLADEER AttentionRobotsDesktop",
                  "assessment": "released definite yes versus no",
                  "behaviour_class_counts": dict(Counter(row.target for row in rows))}
        with threadpool_limits(limits=1):
            if args.phase in ("behaviour", "all"):
                report["behaviour"] = behaviour_report(rows)
            if args.phase in ("fusion", "all"):
                report["fusion"] = fusion_report(args.dataset, args.feature_dir, rows)
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0
    except DatasetError as error:
        print(json.dumps({"error": str(error)}))
    except (OSError, TypeError, KeyError, ValueError):
        print(json.dumps({"error": "invalid_retrospective_input"}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
