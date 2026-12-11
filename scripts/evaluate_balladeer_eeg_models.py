"""Run the fixed Phase 4.5 protocol and emit aggregate results only."""
import argparse
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from train_balladeer_eeg_baselines import read_cohorts
from qraftnet.evaluation.eeg_model_detail import evaluate_detail
from qraftnet.ingestion.balladeer import DatasetError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--feature-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        cohorts, _, source_count, archive_count, _ = read_cohorts(
            args.dataset, args.feature_dir, include_quality=True)
        results = []
        with threadpool_limits(limits=1):
            for (condition, device, rate, channels), rows in sorted(cohorts.items()):
                people, _, labels, _, ages, vectors, quality = zip(*sorted(rows, key=lambda row: row[:2]))
                detail = evaluate_detail(vectors, labels, people, ages, quality)
                results.append({"condition": condition, "device": device, "rate": rate,
                                "channels": len(channels), "class_counts": [labels.count(0), labels.count(1)],
                                **detail})
        print(json.dumps({"source_recordings": source_count, "feature_archives": archive_count,
                          "strata": results}, indent=2, allow_nan=False))
        return 0
    except DatasetError as error:
        print(json.dumps({"error": str(error)}))
    except (KeyError, OSError, TypeError, ValueError):
        print(json.dumps({"error": "invalid_evaluation_input_or_unsupported_cohort"}))
    return 2


if __name__ == "__main__":
    sys.exit(main())
