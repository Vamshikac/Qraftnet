"""Fit and verify the private Robots EPOC X research bundle. Print aggregate counts only."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys

import numpy as np
import scipy
from threadpoolctl import threadpool_limits

from train_balladeer_eeg_baselines import REPO_ROOT, read_cohorts
from qraftnet.eeg.inference import (
    MIN_WINDOWS, SETTINGS, STRATUM, ResearchEEGInference, fit_research_models,
    load_research_bundle, save_research_bundle, summarize_completed_recording,
)
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError


def check_provenance(doc, metadata):
    expected = {
        "settings": asdict(SETTINGS), "minimum_windows": MIN_WINDOWS,
        "numpy_version": np.__version__, "scipy_version": scipy.__version__,
    }
    if (any(doc[key] != value for key, value in expected.items())
            or any(doc["metadata"][key] != getattr(metadata, key)
                   for key in ("units", "reference", "time_origin"))):
        raise DatasetError("training_feature_provenance_mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=os.environ.get("BALLADEER_DATASET_DIR"))
    parser.add_argument("--feature-dir", type=Path, required=True)
    parser.add_argument("--artifact-dir", type=Path, required=True)
    parser.add_argument("--smoke-recordings", type=int, default=0,
                        help="Number of confirmed cohort recordings to reprocess for round-trip checks.")
    args = parser.parse_args()
    if args.dataset is None or args.smoke_recordings < 0:
        parser.error("Provide the dataset and a non-negative smoke recording count.")
    try:
        dataset = BalladeerDataset(args.dataset)
        directory = args.artifact_dir.resolve()
        if any(directory.is_relative_to(path) for path in
               (dataset.root, REPO_ROOT, args.feature_dir.resolve())):
            raise ValueError("artifact_directory_must_be_private_and_separate")
        cohorts, exclusions, _, _, _ = read_cohorts(
            dataset.root, args.feature_dir, stratum=STRATUM, check_provenance=check_provenance,
        )
        rows = sorted(cohorts[STRATUM], key=lambda row: row[:2])
        if not rows or len({row[0] for row in rows}) != len(rows):
            raise ValueError("expected_one_training_recording_per_participant")
        people, sessions, labels, _, ages, vectors = zip(*rows)
        class_counts = (labels.count(0), labels.count(1))
        summaries_by_session = dict(zip(zip(people, sessions), zip(ages, vectors)))
        with threadpool_limits(limits=1):
            models = fit_research_models(vectors, labels, ages)
            before = ResearchEEGInference(models)
            smoke_inputs = []
            if args.smoke_recordings:
                for recording in dataset.inventory().recordings:
                    source_key = (recording.participant.key, recording.session_key)
                    if (recording.device.value != STRATUM[1] or recording.condition != STRATUM[0]
                            or source_key not in summaries_by_session):
                        continue
                    metadata = dataset.metadata(recording)
                    summary = summarize_completed_recording(
                        dataset.quality_samples(recording), metadata,
                        condition=recording.condition, origin="balladeer_release",
                    )
                    age, exported = summaries_by_session[source_key]
                    if not np.array_equal(summary.summary.median.ravel(), exported):
                        raise ValueError("feature_reproduction_mismatch")
                    smoke_inputs.append((summary, age))
                    if len(smoke_inputs) >= args.smoke_recordings:
                        break
                if len(smoke_inputs) != args.smoke_recordings:
                    raise ValueError("insufficient_smoke_recordings")
            path = save_research_bundle(models, directory, class_counts=class_counts)
            after = load_research_bundle(path, trusted_local=True)
            reasons = Counter()
            scored = 0
            for summary, age in smoke_inputs:
                result = after.predict(summary, age_years=age)
                if before.predict(summary, age_years=age) != result:
                    raise ValueError("round_trip_inference_mismatch")
                scored += result.eeg_probability is not None
                reasons.update(result.withheld_reasons)
        print(json.dumps({
            "local_artifact_filename": path.name, "training_participants": len(rows),
            "class_counts_no_yes": class_counts, "feature_columns": len(vectors[0]),
            "assessment_exclusions": exclusions[STRATUM],
            "round_trip_recordings": len(smoke_inputs), "eeg_scored": scored,
            "eeg_withheld": len(smoke_inputs) - scored, "withheld_reasons": reasons,
        }, indent=2))
        return 0
    except (DatasetError, KeyError, OSError, TypeError, ValueError):
        print(json.dumps({"error": "research_bundle_fit_or_verification_failed"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
