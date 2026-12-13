"""Descriptive age sensitivity on the previously evaluated matched cohort."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.linear_model import LinearRegression
from threadpoolctl import threadpool_limits

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from qraftnet.evaluation.eeg_baseline import metrics
from qraftnet.evaluation.robots_baseline import split_cohort
from qraftnet.evaluation.robots_matched import load_cohort
from qraftnet.evaluation.robots_matched_models import fit_models, inputs_for, mean_sd
from qraftnet.ingestion.balladeer import DatasetError


def sensitivity(rows):
    labels = np.array([row.target for row in rows])
    groups = np.array([row.participant for row in rows])
    data = inputs_for(rows)
    age = data["age_only"]
    results = {}
    for name in ("behaviour_only", "eeg_only", "eeg_behaviour"):
        raw, residual = [], []
        for train, test in split_cohort(labels, groups):
            features = data[name]
            # Fit the nuisance regression on training participants only.
            nuisance = LinearRegression().fit(age[train], features[train])
            train_residual = features[train] - nuisance.predict(age[train])
            test_residual = features[test] - nuisance.predict(age[test])
            for train_x, test_x, report in ((features[train], features[test], raw),
                                           (train_residual, test_residual, residual)):
                # Reuse the exact fixed learner used by the matched comparison.
                model = fit_models({"age_only": train_x}, labels[train])["age_only"]
                report.append(metrics(labels[test], model.predict(test_x), model.predict_proba(test_x)[:, 1]))
        results[name] = {
            key: {"original": mean_sd([fold[key] for fold in raw]),
                  "age_residualized": mean_sd([fold[key] for fold in residual]),
                  "paired_delta": mean_sd([a[key] - b[key] for a, b in zip(residual, raw)])}
            for key in ("balanced_accuracy", "auroc")
        }
    return {
        "assessment_class_age_summary": {
            key: {"n": int(sum(labels == label)), **mean_sd(age[labels == label, 0])}
            for label, key in enumerate(("no", "yes"))
        },
        "five_fold_linear_age_residualization": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("behaviour-root", "eeg-root", "feature-dir", "report"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    report = args.report.resolve()
    if report.suffix != ".json" or any(report.is_relative_to(path.resolve()) for path in
                                       (args.behaviour_root, args.eeg_root, args.feature_dir)):
        parser.error("use an aggregate JSON destination outside all inputs")
    try:
        rows, _ = load_cohort(args.behaviour_root, args.eeg_root, args.feature_dir)
        with threadpool_limits(limits=1):
            result = sensitivity(rows)
        report.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (DatasetError, OSError, ValueError, KeyError, TypeError):
        parser.exit(1, "Age sensitivity failed. Check the matched dataset and archive inputs.\n")
    print("Wrote aggregate age sensitivity.")


if __name__ == "__main__":
    main()
