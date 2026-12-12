"""Build aggregate behavioural and paired EEG evaluation reports."""

from collections import Counter

import numpy as np
from sklearn.dummy import DummyClassifier

from balladeer_multimodal_data import CONDITION, check_provenance, pairing_inventory
from train_balladeer_eeg_baselines import read_cohorts
from qraftnet.evaluation.eeg_baseline import baselines
from qraftnet.evaluation.multimodal import (
    BEHAVIOUR_ORIGIN, EEG_ORIGIN, cohort_splits, fuse_probabilities, oof_probability,
    paired_report, score_report,
)
from qraftnet.ingestion.balladeer import DatasetError


def _cohort(rows):
    labels = np.asarray([row.target for row in rows], dtype=int)
    participants = np.asarray([row.participant for row in rows])
    ages = np.asarray([row.age for row in rows], dtype=float).reshape(-1, 1)
    splits = cohort_splits(labels, participants)
    report = {"n": len(rows), "class_counts_no_yes": np.bincount(labels, minlength=2).tolist(),
              "age_missing": int((~np.isfinite(ages)).sum()),
              "test_fold_counts_no_yes": [np.bincount(labels[test], minlength=2).tolist() for _, test in splits]}
    return labels, participants, ages, splits, report


def _predict(specifications, labels, participants, splits):
    return {name: oof_probability(estimator, inputs, labels, participants, splits)
            for name, (estimator, inputs) in specifications.items()}


def _report_scores(labels, predictions, splits):
    return {name: score_report(labels, scores, splits) for name, scores in predictions.items()}


def behaviour_report(rows):
    report = {}
    for name, cohort in (("core", rows), ("hits_subset", [row for row in rows if row.hits is not None])):
        labels, people, ages, splits, summary = _cohort(cohort)
        report[name] = summary
        if not splits:
            summary["skipped"] = "insufficient_class_support"
            continue
        features = np.asarray([row.values for row in cohort])
        models = baselines()
        specs = {"prevalence": (DummyClassifier(strategy="prior"), ages),
                 "age_only": (models["age_only"], ages),
                 "behaviour_logistic": (models["logistic"], features),
                 "behaviour_forest": (models["random_forest"], features)}
        comparisons = [("behaviour_logistic", "age_only"), ("behaviour_forest", "age_only")]
        if name == "hits_subset":
            hits = np.asarray([row.hits for row in cohort])
            specs["hits_only_logistic"] = (models["logistic"], hits)
            specs["behaviour_plus_hits_logistic"] = (models["logistic"], np.column_stack((features, hits)))
            comparisons += [("hits_only_logistic", "behaviour_logistic"),
                            ("behaviour_plus_hits_logistic", "behaviour_logistic")]
        predictions = _predict(specs, labels, people, splits)
        summary["models"] = _report_scores(labels, predictions, splits)
        summary["paired_differences"] = paired_report(labels, predictions, comparisons)
    return report


def _pool(behaviour, eeg, quality, *, quality_guided=True):
    return [fuse_probabilities(b, e, q, behaviour_origin=BEHAVIOUR_ORIGIN, eeg_origin=EEG_ORIGIN,
                               quality_guided=quality_guided)
            for b, e, q in zip(behaviour, eeg, quality, strict=True)]


def _stress_tests(labels, behaviour, eeg, quality, splits):
    n = len(labels)
    absent = [None] * n
    scenarios = {
        "eeg_missing": (behaviour, absent, absent),
        "behaviour_missing": (absent, eeg, quality),
        "eeg_quality_capped_at_0_25": (behaviour, eeg, np.minimum(quality, .25)),
        "eeg_quality_zero": (behaviour, eeg, np.zeros(n)),
        "both_missing": (absent, absent, absent),
    }
    result = {}
    for scenario, inputs in scenarios.items():
        variants = {}
        for name, guided in (("equal_weight", False), ("quality_guided", True)):
            outputs = _pool(*inputs, quality_guided=guided)
            available = [row for row in outputs if row["probability"] is not None]
            variants[name] = {"available": len(available), "withheld": n - len(available)}
            if len(available) == n:
                variants[name]["mean_eeg_weight"] = float(np.mean([row["weights"]["eeg"] for row in available]))
                scores = np.asarray([row["probability"] for row in available])
                variants[name]["performance"] = score_report(labels, scores, splits)["pooled"]
        result[scenario] = variants
    return result


def fusion_report(root, feature_dir, behaviour):
    _, inventory = pairing_inventory(root, behaviour)
    cohorts, exclusions, _, archive_count, _ = read_cohorts(
        root, feature_dir, include_quality=True, check_provenance=check_provenance)
    lookup = {(row.participant, row.session): row for row in behaviour}
    report = []
    for stratum, candidates in sorted(inventory.items()):
        key = (CONDITION, *stratum)
        structural_pairs = {(row.participant.key, row.session_key) for row, _, _ in candidates}
        archive_rows = [row for row in cohorts.get(key, ()) if row[:2] in structural_pairs]
        archive_rows.sort(key=lambda row: row[:2])
        paired = [lookup[row[:2]] for row in archive_rows]
        if any(game.target != eeg[2] for game, eeg in zip(paired, archive_rows, strict=True)):
            raise DatasetError("assessment_join_mismatch")
        labels, people, ages, splits, summary = _cohort(paired)
        device, rate, channels = stratum
        report.append(summary)
        summary.update({"device": device, "rate_hz": rate, "channels": len(channels),
                        "structural_definite_pairs": len(candidates),
                        "structural_class_counts": dict(Counter(target for _, _, target in candidates)),
                        "without_eligible_feature_archive": len(candidates) - len(paired),
                        "archive_exclusions": dict(exclusions.get(key, {}))})
        if not splits:
            summary["skipped"] = "insufficient_class_support"
            continue
        eeg = np.stack([row[5] for row in archive_rows])
        quality = np.asarray([row[6] for row in archive_rows])
        if np.any(quality <= 0):
            raise DatasetError("eligible_eeg_without_usable_coverage")
        game = np.asarray([row.values for row in paired])
        classifiers = baselines()
        eeg_method = "random_forest" if device == "Emotiv EPOC X" and rate == 128 else "logistic"
        summary.update({"eeg_classifier": eeg_method, "eeg_feature_cells_missing": int((~np.isfinite(eeg)).sum()),
                        "eeg_coverage_min_median_max": [float(quality.min()), float(np.median(quality)),
                                                        float(quality.max())],
                        "eeg_coverage_below_0_90": int((quality < .90).sum())})
        predictions = _predict({
            "prevalence": (DummyClassifier(strategy="prior"), ages),
            "age_only": (classifiers["age_only"], ages),
            "behaviour_only": (classifiers["logistic"], game),
            "eeg_only": (classifiers[eeg_method], eeg),
        }, labels, people, splits)
        b, e = predictions["behaviour_only"], predictions["eeg_only"]
        for name, guided in (("equal_weight", False), ("quality_guided", True)):
            pooled = _pool(b, e, quality, quality_guided=guided)
            predictions[name] = np.asarray([row["probability"] for row in pooled])
            if guided:
                summary["mean_quality_guided_eeg_weight"] = float(np.mean([row["weights"]["eeg"] for row in pooled]))
        summary["models"] = _report_scores(labels, predictions, splits)
        summary["paired_differences"] = paired_report(labels, predictions, (
            ("quality_guided", "equal_weight"), ("quality_guided", "age_only"),
            ("quality_guided", "behaviour_only"), ("quality_guided", "eeg_only"),
            ("equal_weight", "behaviour_only"), ("equal_weight", "eeg_only"),
        ))
        summary["availability_stress"] = _stress_tests(labels, b, e, quality, splits)
    return {"feature_archives_read": archive_count, "definite_behaviour_rows": len(behaviour),
            "without_same_session_eeg": len(behaviour) - sum(len(pairs) for pairs in inventory.values()),
            "strata": report}
