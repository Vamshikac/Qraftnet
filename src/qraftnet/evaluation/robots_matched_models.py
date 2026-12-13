"""Fixed logistic and equal-weight baselines for a common matched cohort."""
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from qraftnet.evaluation.eeg_baseline import METRICS, SEED, metrics
from qraftnet.evaluation.robots_baseline import split_cohort
from qraftnet.evaluation.robots_matched import model_inputs

BOOTSTRAP_SEED = 410
BOOTSTRAP_REPEATS = 2000
LATE = "equal_weight_fusion"
GUIDED = "quality_guided_fusion"
CONTRASTS = (
    ("eeg_behaviour", "behaviour_only"), ("eeg_behaviour", "eeg_only"),
    (LATE, "behaviour_only"), (LATE, "eeg_only"),
    ("eeg_behaviour", "age_only"), ("eeg_behaviour_age", "behaviour_age"),
)


def inputs_for(rows):
    return model_inputs(np.stack([row.eeg for row in rows]),
                        np.array([row.behaviour for row in rows], dtype=float),
                        np.array([[row.age] for row in rows], dtype=float))


def fit_models(inputs, labels):
    models = {name: make_pipeline(
        StandardScaler(), LogisticRegression(C=1, max_iter=2000, random_state=SEED)
    ).fit(values, labels) for name, values in inputs.items()}
    models["prevalence"] = DummyClassifier(strategy="most_frequent").fit(inputs["age_only"], labels)
    return models


def predict_models(models, inputs):
    outputs = {}
    for name, model in models.items():
        values = inputs["age_only" if name == "prevalence" else name]
        outputs[name] = model.predict(values), model.predict_proba(values)[:, 1]
    blended = (outputs["eeg_only"][1] + outputs["behaviour_only"][1]) / 2
    outputs[LATE] = (blended >= 0.5).astype(int), blended
    return outputs


def mean_sd(values):
    return {"mean": float(np.mean(values)), "sd": float(np.std(values, ddof=1))}


def _bootstrap_fold(predictions, scores, positives, negatives):
    wins = scores[positives[:, :, None]] - scores[negatives[:, None, :]]
    return {
        "balanced_accuracy": (predictions[positives].mean(axis=1) +
                              (1 - predictions[negatives]).mean(axis=1)) / 2,
        "auroc": ((wins > 0) + 0.5 * (wins == 0)).mean(axis=(1, 2)),
    }


def compare_oof(labels, held_out, outputs, reports, contrasts=CONTRASTS):
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    totals = {name: {key: np.zeros(BOOTSTRAP_REPEATS) for key in ("balanced_accuracy", "auroc")}
              for name in outputs}
    for indices in held_out:
        positive = indices[labels[indices] == 1]
        negative = indices[labels[indices] == 0]
        positives = rng.choice(positive, size=(BOOTSTRAP_REPEATS, len(positive)))
        negatives = rng.choice(negative, size=(BOOTSTRAP_REPEATS, len(negative)))
        for name, (predictions, scores) in outputs.items():
            for key, draws in _bootstrap_fold(predictions, scores, positives, negatives).items():
                totals[name][key] += draws / len(held_out)
    comparisons = {}
    for candidate, reference in contrasts:
        summary = {}
        for key in METRICS:
            deltas = [new[key] - old[key] for new, old in zip(reports[candidate], reports[reference])]
            summary[key] = mean_sd(deltas)
            if key in totals[candidate]:
                delta = totals[candidate][key] - totals[reference][key]
                summary[key]["conditional_paired_bootstrap_95"] = np.quantile(delta, [0.025, 0.975]).tolist()
        comparisons[f"{candidate} minus {reference}"] = summary
    return comparisons


def quality_guided_scores(behaviour_scores, eeg_scores, eeg_quality):
    """Average scores using fixed technical weights for eligible paired inputs."""
    if not np.isfinite(eeg_quality).all() or not ((0 <= eeg_quality) & (eeg_quality <= 1)).all():
        raise ValueError("EEG reliability must be within [0, 1]")
    return (behaviour_scores + eeg_quality * eeg_scores) / (1 + eeg_quality)


def evaluate_matches(rows, *, quality_guided=False):
    labels = np.array([row.target for row in rows])
    groups = np.array([row.participant for row in rows])
    inputs = inputs_for(rows)
    if any(not np.isfinite(values).all() for values in inputs.values()):
        raise ValueError("matched inputs must be finite")
    splits = split_cohort(labels, groups)
    names = (*inputs, "prevalence", LATE)
    contrasts = CONTRASTS
    if quality_guided:
        quality = np.array([row.eeg_quality for row in rows], dtype=float)
        inputs["quality_only"] = quality[:, None]
        names += ("quality_only", GUIDED)
        contrasts += tuple((GUIDED, name) for name in
                           (LATE, "behaviour_only", "eeg_only", "age_only", "eeg_behaviour"))
    reports = {name: [] for name in names}
    oof = {name: (np.empty(len(labels), dtype=int), np.empty(len(labels))) for name in names}
    for index, (train, test) in enumerate(splits, start=1):
        models = fit_models({name: values[train] for name, values in inputs.items()}, labels[train])
        outputs = predict_models(models, {name: values[test] for name, values in inputs.items()})
        if quality_guided:
            guided = quality_guided_scores(outputs["behaviour_only"][1], outputs["eeg_only"][1], quality[test])
            outputs[GUIDED] = (guided >= 0.5).astype(int), guided
        for name, (predictions, scores) in outputs.items():
            oof[name][0][test] = predictions
            oof[name][1][test] = scores
            reports[name].append({"fold": index, **metrics(labels[test], predictions, scores)})
    comparisons = compare_oof(labels, [test for _, test in splits], oof, reports, contrasts)
    return {
        "fold_support": [{"test_yes": int(labels[test].sum()), "test_no": int(len(test) - labels[test].sum()),
                          "train_yes": int(labels[train].sum()), "train_no": int(len(train) - labels[train].sum())}
                         for train, test in splits],
        "models": {name: {
            "folds": folds,
            "summary": {key: mean_sd([fold[key] for fold in folds]) for key in METRICS},
            "pooled_confusion": np.sum([fold["confusion"] for fold in folds], axis=0).tolist(),
        } for name, folds in reports.items()},
        "paired_comparisons": comparisons,
        **({"quality_summary": {
            "eligible_pairs": len(quality),
            "eeg_reliability_min_median_max": np.quantile(quality, [0, 0.5, 1]).tolist(),
            "normalized_eeg_weight_min_median_max": np.quantile(quality / (1 + quality), [0, 0.5, 1]).tolist(),
        }} if quality_guided else {}),
    }
