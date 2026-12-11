"""Audit and evaluate private BALLADEER recording feature archives."""
import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from qraftnet.eeg.features import FEATURES
from qraftnet.evaluation.eeg_baseline import assessment_target, evaluate, participant_splits
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError


def read_cohorts(root, feature_directory, *, include_quality=False, stratum=None, check_provenance=None):
    dataset = BalladeerDataset(root)
    inventory = dataset.inventory()
    feature_directory = feature_directory.resolve()
    if feature_directory.is_relative_to(REPO_ROOT) or feature_directory.is_relative_to(dataset.root):
        raise DatasetError("feature_directory_must_be_external")
    records = {(r.participant.key, r.condition, r.session_key, r.device.value): r
               for r in inventory.recordings}
    demographics = json.loads((dataset.root / "users_demographics.json").read_text(encoding="utf-8-sig"))
    ages = {p["user"]: float(p["age"]) if type(p.get("age")) in (int, float) else math.nan
            for p in demographics}
    cohorts, excluded = defaultdict(list), defaultdict(Counter)
    seen = set()
    archive_subjects = defaultdict(set)
    for path in feature_directory.glob("*.npz"):
        if not path.resolve().is_relative_to(feature_directory):
            raise DatasetError("archive_outside_feature_directory")
        with np.load(path, allow_pickle=False) as archive:
            doc = json.loads(archive["metadata"].item())
            meta = doc["metadata"]
            identity = (doc["participant"], doc["condition"], doc["session"], meta["device"])
            if identity in seen or identity not in records:
                raise DatasetError("duplicate_or_unmatched_recording_archive")
            seen.add(identity)
            recording = records[identity]
            expected = dataset.metadata(recording)
            key = (recording.condition, recording.device.value, expected.rate_hz, expected.scalp_channels)
            if stratum is not None and key != stratum:
                continue
            channels = tuple(meta["scalp_channels"])
            if (doc["schema"], tuple(doc["features"]), channels, meta["rate_hz"]) != (
                1, FEATURES, expected.scalp_channels, expected.rate_hz
            ):
                raise DatasetError("feature_schema_or_montage_mismatch")
            if check_provenance is not None:
                check_provenance(doc, expected)
            if not doc["recording_row_eligible"]:
                excluded[key]["ineligible_recording_summary"] += 1
                continue
            values = np.asarray(archive["recording_median"], dtype=float)
            if values.shape != (len(channels), len(FEATURES)):
                raise DatasetError("feature_shape_mismatch")
            if not np.isfinite(values).any():
                excluded[key]["all_missing_recording_summary"] += 1
                continue
            assessment = recording.participant.assessment
            archive_subjects[assessment].add(recording.participant.key)
            target = assessment_target(assessment)
            if target is None:
                excluded[key]["undetermined_assessment"] += 1
                continue
            row = (recording.participant.key, recording.session_key, target,
                   recording.participant.recruitment.value, ages[recording.participant.key], values.ravel())
            if include_quality:
                qc = json.loads(archive["recording_qc"].item())
                usable, total = qc["usable_samples"], qc["rows"]
                if not 0 <= usable <= total or total <= 0:
                    raise DatasetError("invalid_recording_quality_counts")
                row += (usable / total,)
            cohorts[key].append(row)
    if not seen:
        raise DatasetError("no_recording_archives")
    return cohorts, excluded, len(records), len(seen), archive_subjects


def class_stats(labels, people, ages, recruitment, target):
    positions = np.flatnonzero(labels == target)
    _, first = np.unique(people[positions], return_index=True)
    indices = positions[first]
    observed = ages[indices]
    observed = observed[np.isfinite(observed)]
    return {
        "recordings": len(positions), "participants": len(indices),
        "age_known": len(observed), "age_mean": float(np.mean(observed)) if len(observed) else None,
        "age_sd": float(np.std(observed, ddof=1)) if len(observed) > 1 else None,
        "recruitment": Counter(recruitment[i] for i in indices),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=os.environ.get("BALLADEER_DATASET_DIR"))
    parser.add_argument("--feature-dir", type=Path, required=True)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if args.dataset is None:
        parser.error("Provide --dataset or set BALLADEER_DATASET_DIR.")
    try:
        cohorts, excluded, source_records, archive_count, archive_subjects = read_cohorts(Path(args.dataset), args.feature_dir)
        report = []
        participant_union = set()
        evaluable_union = set()
        with threadpool_limits(limits=1):
            for key in sorted(cohorts.keys() | excluded.keys()):
                condition, device, rate, channels = key
                rows = sorted(cohorts[key], key=lambda row: row[:2])
                result = {"condition": condition, "device": device, "rate_hz": rate,
                          "channels": len(channels), "exclusions": excluded[key], "recordings": len(rows)}
                report.append(result)
                if not rows:
                    result["skipped"] = "no_definite_eligible_assessments"
                    continue
                people, _, labels, recruitment, ages, vectors = zip(*rows)
                people, labels, ages, matrix = map(np.asarray, (people, labels, ages, vectors))
                participant_union.update(people)
                missing = ~np.isfinite(matrix)
                splits = participant_splits(labels, people)
                result.update(
                    matrix_shape=list(matrix.shape), participants=len(set(people)),
                    missing_cells=int(missing.sum()), rows_with_missing=int(missing.any(axis=1).sum()),
                    columns_all_missing=int(missing.all(axis=0).sum()),
                    classes={name: class_stats(labels, people, ages, recruitment, value)
                             for name, value in (("no", 0), ("yes", 1))},
                    repeated_participant_recordings=bool(len(set(people)) < len(people)),
                    folds=[{"train_recordings": len(train), "test_recordings": len(test),
                            "train_participants": len(set(people[train])),
                            "test_participants": len(set(people[test])),
                            "test_no": int((labels[test] == 0).sum()), "test_yes": int((labels[test] == 1).sum())}
                           for train, test in splits],
                )
                if not splits:
                    result["skipped"] = "fewer_than_two_participants_in_a_class"
                else:
                    evaluable_union.update(people)
                    if not args.audit_only:
                        result["models"] = evaluate(matrix, labels, people, ages, splits)
        print(json.dumps({
            "target": "released_assessment_yes_vs_no", "audit_only": args.audit_only,
            "source_eeg_recordings": source_records, "feature_archives": archive_count,
            "recordings_without_archive": source_records - archive_count,
            "eligible_unique_participants": len(participant_union),
            "evaluable_unique_participants": len(evaluable_union),
            "archive_participants_by_assessment": {status: len(ids) for status, ids in archive_subjects.items()},
            "strata": report,
        }, indent=2, allow_nan=False))
        return 0
    except DatasetError as error:
        print(json.dumps({"error": str(error)}))
        return 2
    except (KeyError, OSError, TypeError, ValueError):
        print(json.dumps({"error": "invalid_feature_or_demographic_input"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
