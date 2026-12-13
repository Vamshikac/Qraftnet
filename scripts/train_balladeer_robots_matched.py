"""Audit exact BALLADEER pairs and evaluate fixed matched-session research models."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from qraftnet.behavior.robots import BLOCKS
from qraftnet.behavior.robots_inference import versions
from qraftnet.evaluation.eeg_baseline import SEED
from qraftnet.evaluation.robots_matched import EEG_COLUMNS, SCHEMA, load_cohort
from qraftnet.evaluation.robots_matched_bundle import save
from qraftnet.evaluation.robots_matched_models import (
    BOOTSTRAP_REPEATS, BOOTSTRAP_SEED, evaluate_matches, fit_models, inputs_for,
)
from qraftnet.ingestion.balladeer import DatasetError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("behaviour-root", "eeg-root", "feature-dir", "report"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--private-bundle", type=Path, help="Optional full-cohort local refit after evaluation")
    parser.add_argument("--quality-guided", action="store_true", help="Evaluate the fixed quality-weighted fusion rule")
    args = parser.parse_args()
    inputs = [args.behaviour_root.resolve(), args.eeg_root.resolve(), args.feature_dir.resolve()]
    if any(args.report.resolve().is_relative_to(path) for path in inputs) or args.report.suffix != ".json":
        parser.error("use an aggregate JSON destination outside input directories")
    if args.private_bundle and any(args.private_bundle.resolve().is_relative_to(path) for path in inputs):
        parser.error("keep the private bundle outside the input directories")
    try:
        rows, audit = load_cohort(args.behaviour_root, args.eeg_root, args.feature_dir)
        with threadpool_limits(limits=1):
            evaluation = evaluate_matches(rows, quality_guided=args.quality_guided)
            if args.private_bundle:
                models = fit_models(inputs_for(rows), np.array([row.target for row in rows]))
                save(args.private_bundle, models)
        report = {"schema": SCHEMA, "versions": versions(), "audit": audit,
                  "eeg_columns": EEG_COLUMNS, "behaviour_columns": BLOCKS,
                  "method": {"split_seed": SEED, "folds": 5, "logistic_C": 1,
                             "bootstrap_draws": BOOTSTRAP_REPEATS, "bootstrap_seed": BOOTSTRAP_SEED,
                             "late_weights": [0.5, 0.5]},
                  **evaluation}
        if args.quality_guided:
            report["method"]["quality_guided"] = {
                "eeg_reliability": "usable observed sample coverage times mean channel window support",
                "behaviour_reliability": 1.0,
                "score": "(behaviour_score + eeg_reliability * eeg_score) / (1 + eeg_reliability)",
                "threshold": 0.5,
                "calibration": "none, same branch scores as the equal-weight baseline",
            }
        args.report.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (DatasetError, OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Matched analysis failed ({type(exc).__name__}). Check release inventories and private inputs.\n")
    print(f"Saved aggregate results for {len(rows)} matched participants.")


if __name__ == "__main__":
    main()
