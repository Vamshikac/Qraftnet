"""Fixed EEG baselines with participant-stratified evaluation."""
import numpy as np
from sklearn.base import clone
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

SEED = 42
MAX_FOLDS = 5
METRICS = ("accuracy", "balanced_accuracy", "precision", "recall", "specificity", "f1", "auroc")


def assessment_target(assessment):
    """Map definite released assessments to binary outcomes."""
    return {"yes": 1, "no": 0, "undetermined": None}[assessment]


def _participant_labels(labels, groups):
    participants, membership = np.unique(groups, return_inverse=True)
    targets = np.empty(len(participants), dtype=int)
    for index in range(len(participants)):
        observed = np.unique(labels[membership == index])
        if observed.size != 1 or observed[0] not in (0, 1):
            raise ValueError("inconsistent_participant_labels")
        targets[index] = observed[0]
    return targets, membership


def participant_splits(labels, groups):
    """Stratify unique participants, then map splits onto their recording rows."""
    labels, groups = np.asarray(labels), np.asarray(groups)
    if labels.ndim != 1 or groups.shape != labels.shape:
        raise ValueError("invalid_group_dimensions")
    targets, membership = _participant_labels(labels, groups)
    folds = min(MAX_FOLDS, *np.bincount(targets, minlength=2))
    if folds < 2:
        return []
    splitter = StratifiedKFold(n_splits=folds, shuffle=True, random_state=SEED)
    return [
        (np.flatnonzero(np.isin(membership, train)), np.flatnonzero(np.isin(membership, test)))
        for train, test in splitter.split(np.zeros(len(targets)), targets)
    ]


def baselines():
    def imputer():
        return SimpleImputer(strategy="median", keep_empty_features=True)

    def logistic():
        return make_pipeline(imputer(), StandardScaler(),
                             LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000, random_state=SEED))

    return {
        "majority": DummyClassifier(strategy="most_frequent"),
        "logistic": logistic(),
        "svm": make_pipeline(imputer(), StandardScaler(), SVC(C=1.0, kernel="rbf", gamma="scale")),
        "random_forest": make_pipeline(imputer(), RandomForestClassifier(
            n_estimators=200, min_samples_leaf=2, max_features="sqrt", random_state=SEED, n_jobs=1)),
        "age_only": logistic(),
    }


def metrics(labels, predictions, scores):
    tn, fp, fn, tp = confusion_matrix(labels, predictions, labels=[0, 1]).ravel()
    def divide(a, b):
        return float(a / b) if b else 0.0

    recall, specificity = divide(tp, tp + fn), divide(tn, tn + fp)
    return {
        "accuracy": divide(tp + tn, tp + tn + fp + fn),
        "balanced_accuracy": (recall + specificity) / 2,
        "precision": divide(tp, tp + fp),
        "recall": recall,
        "specificity": specificity,
        "f1": divide(2 * tp, 2 * tp + fp + fn),
        "auroc": float(roc_auc_score(labels, scores)) if np.unique(labels).size == 2 else None,
        "confusion": [[int(tn), int(fp)], [int(fn), int(tp)]],
    }


def _group_scores(labels, groups, scores):
    targets, membership = _participant_labels(labels, groups)
    averages = np.bincount(membership, weights=scores) / np.bincount(membership)
    return targets, averages


def _fold_summary(folds):
    result = {}
    for metric in METRICS:
        values = [fold[metric] for fold in folds if fold[metric] is not None]
        result[metric] = [float(np.mean(values)), float(np.std(values, ddof=1))] if len(values) > 1 else [None, None]
    return result


def evaluate(matrix, labels, groups, ages, splits):
    """Fit each pipeline exclusively on the training rows of a shared split."""
    matrix = np.asarray(matrix, dtype=float)
    matrix = np.where(np.isfinite(matrix), matrix, np.nan)
    ages = np.asarray(ages, dtype=float).reshape(-1, 1)
    ages = np.where(np.isfinite(ages), ages, np.nan)
    labels, groups = np.asarray(labels), np.asarray(groups)
    if not splits:
        raise ValueError("insufficient_class_support")
    assigned = np.zeros(len(labels), dtype=int)
    for train, test in splits:
        if np.intersect1d(groups[train], groups[test]).size:
            raise ValueError("participant_overlap")
        assigned[test] += 1
    if not np.all(assigned == 1):
        raise ValueError("invalid_evaluation_partition")

    results = {}
    for name, estimator in baselines().items():
        inputs = ages if name == "age_only" else matrix
        threshold = 0.0 if name == "svm" else 0.5
        scores = np.empty(len(labels))
        by_recording, by_participant = [], []
        for train, test in splits:
            model = clone(estimator).fit(inputs[train], labels[train])
            current = (model.decision_function(inputs[test]) if name == "svm"
                       else model.predict_proba(inputs[test])[:, 1])
            scores[test] = current
            by_recording.append(metrics(labels[test], current > threshold, current))
            targets, means = _group_scores(labels[test], groups[test], current)
            by_participant.append(metrics(targets, means > threshold, means))
        targets, means = _group_scores(labels, groups, scores)
        results[name] = {
            "recording_folds": by_recording, "participant_folds": by_participant,
            "recording_mean_sd": _fold_summary(by_recording),
            "participant_mean_sd": _fold_summary(by_participant),
            "recording_pooled_oof": metrics(labels, scores > threshold, scores),
            "participant_pooled_oof": metrics(targets, means > threshold, means),
        }
    return results
