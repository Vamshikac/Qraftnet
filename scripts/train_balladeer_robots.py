"""Evaluate fixed Attention Robots baselines and optionally refit a private bundle."""
import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from qraftnet.behavior.robots import BLOCKS, HITS, MAX_BOTS, SCHEMA, read_cohort
from qraftnet.behavior.robots_inference import save_bundle, versions
from qraftnet.evaluation.robots_baseline import (
    IMPORTANCE_REPEATS, SEED, estimators, evaluate, paired_deltas, split_cohort,
)


def evaluate_cohort(rows):
    labels = np.array([row.target for row in rows])
    groups = np.array([row.participant for row in rows])
    matrix = np.array([row.blocks for row in rows], dtype=float)
    splits = split_cohort(labels, groups)
    primary = evaluate(matrix, labels, BLOCKS, splits, importance=True)
    balanced = evaluate(matrix, labels, BLOCKS, splits, balanced=True)
    max_bots = np.column_stack([matrix, [row.max_bots for row in rows]])
    max_bots_models = evaluate(max_bots, labels, BLOCKS + MAX_BOTS, splits)

    available = np.array([row.hits is not None for row in rows])
    hits_labels, hits_groups = labels[available], groups[available]
    hits_splits = split_cohort(hits_labels, hits_groups)
    hits_baseline = evaluate(matrix[available], hits_labels, BLOCKS, hits_splits)
    hits = np.column_stack([matrix[available], [row.hits for row in rows if row.hits is not None]])
    hits_augmented = evaluate(hits, hits_labels, BLOCKS + HITS, hits_splits)

    def counts(y):
        return {"no": int(np.sum(y == 0)), "yes": int(np.sum(y == 1))}

    def fold_support(y, splits):
        return [{"train": counts(y[train]), "test": counts(y[test])} for train, test in splits]

    return {
        "schema": SCHEMA, "versions": versions(), "seed": SEED,
        "target": "definite released BALLADEER assessment status",
        "cohort": {"participants": len(groups), "sessions": len(rows), "support": counts(labels),
                   "hits_present": counts(hits_labels), "hits_absent": counts(labels[~available])},
        "held_out_fold_support": fold_support(labels, splits),
        "model_parameters": {name: model.get_params(deep=False) | {
            "steps": [(step, est.get_params(deep=False)) for step, est in model.steps]
        } if hasattr(model, "steps") else model.get_params(deep=False)
            for name, model in estimators().items()},
        "importance_repeats": IMPORTANCE_REPEATS,
        "primary": {"columns": BLOCKS, "models": primary},
        "class_weight_sensitivity": {"models": balanced, "paired_delta_vs_primary": paired_deltas(primary, balanced)},
        "max_bots_sensitivity": {"columns": BLOCKS + MAX_BOTS, "models": max_bots_models,
                                 "paired_delta_vs_primary": paired_deltas(primary, max_bots_models)},
        "hits_sensitivity": {"columns": BLOCKS + HITS, "held_out_fold_support": fold_support(hits_labels, hits_splits),
                             "blocks_only": hits_baseline, "blocks_plus_hits": hits_augmented,
                             "paired_delta_vs_blocks": paired_deltas(hits_baseline, hits_augmented)},
    }, matrix, labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=os.environ.get("BALLADEER_DATASET_DIR"))
    parser.add_argument("--report", type=Path, required=True, help="Destination for aggregate JSON only")
    parser.add_argument("--refit", choices=estimators(), help="Explicit model name for private full-cohort refit")
    parser.add_argument("--private-bundle", type=Path)
    args = parser.parse_args()
    if not args.dataset or bool(args.refit) != bool(args.private_bundle):
        parser.error("provide a dataset, and pair --refit with --private-bundle if needed")
    report_path = args.report.resolve()
    if report_path.suffix != ".json" or report_path.is_relative_to(args.dataset.resolve()):
        parser.error("aggregate report must be a .json file outside the dataset")
    try:
        rows = read_cohort(args.dataset)
        if (len(rows), sum(row.target for row in rows)) != (131, 86):
            raise ValueError("cohort does not match the audited 131 participants and class counts")
        with threadpool_limits(limits=1):
            report, matrix, labels = evaluate_cohort(rows)
            if args.refit:
                if args.private_bundle.resolve().is_relative_to(args.dataset.resolve()):
                    raise ValueError("private bundle must be outside the dataset")
                save_bundle(args.private_bundle, args.refit, matrix, labels)
        report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Robots training failed ({type(exc).__name__}). Check inputs and output destinations.\n")
    print("Wrote aggregate evaluation for 131 participants.")


if __name__ == "__main__":
    main()
