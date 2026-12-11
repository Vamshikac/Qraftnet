"""Fixed, paired retrospective EEG evaluation. Predictions stay in memory."""
import numpy as np
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import log_loss, roc_auc_score

from qraftnet.eeg.features import FEATURES
from qraftnet.evaluation.eeg_baseline import baselines, metrics, participant_splits

FEATURE_GROUPS = {
    "power": tuple(x for x in FEATURES if "_power_uv2" in x or "_relative_power" in x),
    "ratio": ("theta_beta_ratio",),
    "time": ("mad_uv", "line_length_uv_per_s", "hjorth_activity_uv2", "hjorth_mobility_per_s"),
    "complexity": ("hjorth_complexity", "spectral_entropy"),
}


def calibration(labels, probability):
    labels, probability = np.asarray(labels), np.asarray(probability)
    if not np.all(np.isfinite(probability) & (probability >= 0) & (probability <= 1)):
        raise ValueError("expected_valid_probabilities")
    bins = np.minimum((probability * 5).astype(int), 4)
    points = []
    for index in range(5):
        keep = bins == index
        if keep.any():
            points.append([index, int(keep.sum()), float(probability[keep].mean()), float(labels[keep].mean())])
    return {
        "brier": float(np.mean((probability - labels) ** 2)),
        "log_loss": float(log_loss(labels, probability, labels=[0, 1])),
        "ece": sum(n * abs(p - y) for _, n, p, y in points) / len(labels),
        "curve": points,
    }


def paired_intervals(labels, candidate, reference, draws=2000):
    """Paired class-stratified participant bootstrap of fixed OOF predictions."""
    labels, candidate, reference = map(np.asarray, (labels, candidate, reference))
    rng = np.random.default_rng(45)
    positive, negative = labels == 1, labels == 0
    n1, n0 = int(positive.sum()), int(negative.sum())
    if min(n1, n0) < 5:
        return None
    w1 = rng.multinomial(n1, np.full(n1, 1 / n1), draws)
    w0 = rng.multinomial(n0, np.full(n0, 1 / n0), draws)
    def auc_grid(scores):
        d = scores[positive, None] - scores[None, negative]
        return (d > 0).astype(float) + 0.5 * (d == 0)
    a, b = auc_grid(candidate), auc_grid(reference)
    def auc_draws(grid):
        return ((w1 @ grid) * w0).sum(axis=1) / (n1 * n0)
    squared = (candidate - labels) ** 2 - (reference - labels) ** 2
    brier_draws = (w1 @ squared[positive] + w0 @ squared[negative]) / len(labels)
    def interval(point, samples):
        return [float(point), *np.quantile(samples, [.025, .975]).tolist()]
    return {
        "candidate_auc": interval(a.mean(), auc_draws(a)),
        "delta_auc": interval((a - b).mean(), auc_draws(a - b)),
        "delta_brier": interval(squared.mean(), brier_draws),
    }


def subset_scores(labels, scores, keep):
    counts = np.bincount(labels[keep], minlength=2).tolist()
    if min(counts) < 5:
        return {"class_counts": counts, "metrics": None}
    return {"class_counts": counts, "metrics": {
        name: {"auc": float(roc_auc_score(labels[keep], p[keep])),
               "brier": float(np.mean((labels[keep] - p[keep]) ** 2))}
        for name, p in scores.items()
    }}


def evaluate_detail(matrix, labels, groups, ages, quality):
    matrix, labels, groups, ages, quality = map(np.asarray, (matrix, labels, groups, ages, quality))
    if len(np.unique(groups)) != len(groups):
        raise ValueError("detailed_evaluation_requires_one_recording_per_participant_per_stratum")
    matrix = np.where(np.isfinite(matrix), matrix, np.nan)
    age = ages.reshape(-1, 1)
    splits = participant_splits(labels, groups)
    if not splits:
        return {"skipped": "insufficient_class_support"}
    models = baselines()
    combined = np.column_stack((age, matrix))
    specifications = {
        "age": (models["age_only"], age),
        "eeg_logistic": (models["logistic"], matrix),
        "age_eeg_logistic": (models["logistic"], combined),
        "eeg_forest": (models["random_forest"], matrix),
        "age_eeg_forest": (models["random_forest"], combined),
        "balanced_eeg_forest": (clone(models["random_forest"]).set_params(randomforestclassifier__class_weight="balanced"), matrix),
        "eeg_svm_sigmoid": (models["svm"], matrix),
    }
    names = np.tile(FEATURES, matrix.shape[1] // len(FEATURES))
    for family, features in FEATURE_GROUPS.items():
        specifications["drop_" + family] = (models["logistic"], np.column_stack((age, matrix[:, ~np.isin(names, features)])))
    scores = {name: np.empty(len(labels)) for name in (*specifications, "prevalence")}
    diagnostics = []
    for train, test in splits:
        scores["prevalence"][test] = labels[train].mean()
        inner = participant_splits(labels[train], groups[train])
        for name, (model, inputs) in specifications.items():
            fitted = clone(model)
            if name == "eeg_svm_sigmoid":
                if not inner:
                    scores[name][test] = np.nan
                    continue
                fitted = CalibratedClassifierCV(fitted, method="sigmoid", cv=inner, ensemble=False)
            scores[name][test] = fitted.fit(inputs[train], labels[train]).predict_proba(inputs[test])[:, 1]
        forest = scores["eeg_forest"][test]
        balanced = scores["balanced_eeg_forest"][test]
        diagnostics.append({"train_prevalence": float(labels[train].mean()),
                            "forest_probability_range": [float(forest.min()), float(forest.max())],
                            "forest_predicted_positive": int((forest > .5).sum()),
                            "balanced_predicted_positive": int((balanced > .5).sum()),
                            "test_n": len(test)})
    scores = {name: p for name, p in scores.items() if np.isfinite(p).all()}
    report = {}
    for name, p in scores.items():
        report[name] = {**metrics(labels, p > .5, p), **calibration(labels, p),
                        "mean_fold_auc": float(np.mean([roc_auc_score(labels[test], p[test]) for _, test in splits]))}
    reference = scores["age"]
    return {
        "models": report, "forest_folds": diagnostics,
        "paired_vs_age": {name: paired_intervals(labels, scores[name], reference)
                          for name in ("eeg_logistic", "age_eeg_logistic", "eeg_forest", "age_eeg_forest")},
        "ablation_vs_full": {name: paired_intervals(labels, p, scores["age_eeg_logistic"])
                             for name, p in scores.items() if name.startswith("drop_")},
        "age_strata": {name: subset_scores(labels, scores, keep)
                       for name, keep in {"under_12": ages < 12, "12_or_older": ages >= 12}.items()},
        "quality_strata": {name: subset_scores(labels, scores, keep) for name, keep in
                           {"below_90_percent": quality < .9, "at_least_90_percent": quality >= .9}.items()},
        "quality_missing": int((~np.isfinite(quality)).sum()),
    }
