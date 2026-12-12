"""Participant-held-out baselines and session-level BALLADEER late fusion."""

import numpy as np
from sklearn.base import clone

from qraftnet.evaluation.eeg_baseline import metrics, participant_splits
from qraftnet.evaluation.eeg_model_detail import paired_intervals

BEHAVIOUR_ORIGIN = "balladeer_robots_summary"
EEG_ORIGIN = "balladeer_robots_recording"
BOOTSTRAP_DRAWS = 2000
REPORT_METRICS = ("balanced_accuracy", "auroc", "sensitivity", "specificity", "brier")


def fuse_probabilities(behaviour, eeg, coverage, *, behaviour_origin, eeg_origin, quality_guided=True):
    """Pool two eligible, same-session research branch probabilities."""
    if ((behaviour is not None and behaviour_origin != BEHAVIOUR_ORIGIN)
            or (eeg is not None and eeg_origin != EEG_ORIGIN)):
        return {"probability": None, "weights": None, "reason": "unsupported_modality_origin"}
    for score in (behaviour, eeg, coverage):
        if score is not None and not 0 <= score <= 1:
            raise ValueError("score_or_coverage_out_of_range")
    eeg_weight = 0.0
    if eeg is not None:
        if coverage is None:
            raise ValueError("eeg_coverage_required")
        if coverage > 0:
            eeg_weight = float(coverage) if quality_guided else 1.0
    behaviour_weight = float(behaviour is not None)
    total = behaviour_weight + eeg_weight
    if not total:
        return {"probability": None, "weights": None, "reason": "no_eligible_modalities"}
    weights = {"behaviour": behaviour_weight / total, "eeg": eeg_weight / total}
    probability = weights["behaviour"] * (behaviour or 0) + weights["eeg"] * (eeg or 0)
    return {"probability": float(probability), "weights": weights, "reason": None}


def cohort_splits(labels, participants):
    if len(np.unique(participants)) != len(participants):
        raise ValueError("one_observation_per_participant_required")
    return participant_splits(labels, participants)


def oof_probability(estimator, inputs, labels, participants, splits):
    inputs, labels, participants = map(np.asarray, (inputs, labels, participants))
    inputs = np.where(np.isfinite(inputs), inputs, np.nan)
    if (inputs.ndim != 2 or len(inputs) != len(labels) or labels.shape != participants.shape
            or len(np.unique(participants)) != len(participants) or not splits):
        raise ValueError("invalid_evaluation_cohort")
    indices = np.arange(len(labels))
    evaluated = np.zeros(len(labels), dtype=int)
    scores = np.empty(len(labels))
    for train, test in splits:
        if np.intersect1d(participants[train], participants[test]).size:
            raise ValueError("participant_overlap")
        if (len(train) + len(test) != len(labels)
                or not np.array_equal(np.sort(np.r_[train, test]), indices)
                or np.unique(labels[train]).size != 2):
            raise ValueError("invalid_evaluation_partition")
        model = clone(estimator).fit(inputs[train], labels[train])
        scores[test] = model.predict_proba(inputs[test])[:, 1]
        evaluated[test] += 1
    if not np.all(evaluated == 1):
        raise ValueError("invalid_evaluation_partition")
    return scores


def _metrics(labels, scores):
    result = metrics(labels, scores > 0.5, scores)
    result["sensitivity"] = result["recall"]
    result["brier"] = float(np.mean((scores - labels) ** 2))
    return {name: result[name] for name in (*REPORT_METRICS, "confusion")}


def _intervals(labels, scores):
    positive, negative = labels == 1, labels == 0
    n1, n0 = int(positive.sum()), int(negative.sum())
    if min(n1, n0) < 5:
        return None
    rng = np.random.default_rng(45)
    w1 = rng.multinomial(n1, np.full(n1, 1 / n1), BOOTSTRAP_DRAWS)
    w0 = rng.multinomial(n0, np.full(n0, 1 / n0), BOOTSTRAP_DRAWS)
    sensitivity = (w1 @ (scores[positive] > .5)) / n1
    specificity = (w0 @ (scores[negative] <= .5)) / n0
    scores_diff = scores[positive, None] - scores[None, negative]
    ranks = (scores_diff > 0) + .5 * (scores_diff == 0)
    auroc = ((w1 @ ranks) * w0).sum(axis=1) / (n1 * n0)
    squared = (scores - labels) ** 2
    brier = (w1 @ squared[positive] + w0 @ squared[negative]) / len(labels)
    return {name: np.quantile(values, [.025, .975]).tolist()
            for name, values in zip(REPORT_METRICS, ((sensitivity + specificity) / 2, auroc,
                                                    sensitivity, specificity, brier))}


def score_report(labels, scores, splits):
    """Summarize held-out scores. Confidence intervals condition on the fitted folds."""
    labels, scores = map(np.asarray, (labels, scores))
    if (labels.shape != scores.shape or labels.ndim != 1 or set(labels) != {0, 1}
            or not np.all(np.isfinite(scores) & (scores >= 0) & (scores <= 1))):
        raise ValueError("invalid_retrospective_scores")
    folds = [_metrics(labels[test], scores[test]) for _, test in splits]
    return {"pooled": _metrics(labels, scores), "folds": folds,
            "fold_mean": {name: float(np.mean([fold[name] for fold in folds])) for name in REPORT_METRICS},
            "conditional_95": _intervals(labels, scores)}


def paired_report(labels, predictions, comparisons):
    return {f"{candidate}_vs_{reference}": paired_intervals(
        labels, predictions[candidate], predictions[reference], draws=BOOTSTRAP_DRAWS)
        for candidate, reference in comparisons}
