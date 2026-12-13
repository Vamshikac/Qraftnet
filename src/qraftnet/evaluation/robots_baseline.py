"""Fixed-model participant-grouped validation for original BALLADEER Robots scores."""
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.utils.class_weight import compute_sample_weight

from qraftnet.evaluation.eeg_baseline import METRICS, SEED, metrics, participant_splits

IMPORTANCE_REPEATS = 20


def estimators():
    # All settings are fixed before inspecting the evaluation results.
    return {
        "dummy": DummyClassifier(strategy="most_frequent"),
        "logistic": make_pipeline(
            StandardScaler(), LogisticRegression(C=1.0, max_iter=2000, random_state=SEED)
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=200, min_samples_leaf=2, max_features="sqrt", random_state=SEED, n_jobs=1
        ),
        "svm": make_pipeline(StandardScaler(), SVC(C=1.0, kernel="rbf", gamma="scale")),
        "gradient_boosting": GradientBoostingClassifier(
            n_estimators=100, learning_rate=0.05, max_depth=2, random_state=SEED
        ),
    }


def scores(model, values):
    if hasattr(model, "decision_function"):
        return model.decision_function(values), "decision_margin"
    return model.predict_proba(values)[:, 1], "uncalibrated_model_score"


def split_cohort(labels, groups):
    splits = participant_splits(labels, groups)
    if len(splits) != 5:
        raise ValueError("the protocol requires five evaluable participant folds")
    held_out = np.concatenate([test for _, test in splits])
    if not np.array_equal(np.sort(held_out), np.arange(len(labels))):
        raise ValueError("held-out rows must partition the cohort")
    for train, test in splits:
        if (np.intersect1d(groups[train], groups[test]).size
                or len(np.unique(labels[train])) != 2 or len(np.unique(labels[test])) != 2):
            raise ValueError("invalid participant-stratified split")
    return splits


def _mean_sd(values):
    return {"mean": float(np.mean(values)), "sd": float(np.std(values, ddof=1))}


def evaluate(matrix, labels, columns, splits, *, balanced=False, importance=False):
    if not np.isfinite(matrix).all() or matrix.shape != (len(labels), len(columns)):
        raise ValueError("invalid feature matrix")
    result = {}
    for name, model in estimators().items():
        folds, importance_by_fold = [], []
        for index, (train, test) in enumerate(splits):
            kwargs = {}
            if balanced and name != "dummy":
                weight_key = f"{model.steps[-1][0]}__sample_weight" if hasattr(model, "steps") else "sample_weight"
                kwargs[weight_key] = compute_sample_weight("balanced", labels[train])
            model.fit(matrix[train], labels[train], **kwargs)
            predictions = model.predict(matrix[test])
            fold = metrics(labels[test], predictions, scores(model, matrix[test])[0])
            folds.append({"fold": index + 1, **fold})
            if importance and name != "dummy":
                drops = permutation_importance(
                    model, matrix[test], labels[test], scoring="roc_auc",
                    n_repeats=IMPORTANCE_REPEATS, random_state=SEED + index, n_jobs=1
                )
                importance_by_fold.append(drops.importances_mean)
        report = {
            "folds": folds,
            "summary": {key: _mean_sd([fold[key] for fold in folds]) for key in METRICS},
            "pooled_confusion": np.sum([fold["confusion"] for fold in folds], axis=0).tolist(),
        }
        if importance_by_fold:
            report["permutation_importance_auroc_drop"] = {
                name: _mean_sd(values) for name, values in zip(columns, np.asarray(importance_by_fold).T)
            }
        result[name] = report
    dummy = result["dummy"]["folds"]
    for report in result.values():
        report["paired_delta_vs_dummy"] = {
            key: _mean_sd([fold[key] - base[key] for fold, base in zip(report["folds"], dummy)])
            for key in METRICS
        }
    return result


def paired_deltas(before, after):
    return {
        name: {
            key: _mean_sd([new[key] - old[key] for old, new in zip(before[name]["folds"], model["folds"])])
            for key in METRICS
        }
        for name, model in after.items()
    }
