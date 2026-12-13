"""Score a verified original Robots/EEG pair into a private local JSON file."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from qraftnet.behavior.robots import read_summary
from qraftnet.evaluation.robots_matched import (
    SCHEMA, behavioural_index, eeg_vector, external_directory, model_inputs, read_archive, supported_recordings,
)
from qraftnet.evaluation.robots_matched_bundle import load
from qraftnet.evaluation.robots_matched_models import predict_models
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("behaviour-root", "eeg-root", "feature-archive", "bundle", "private-output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--trusted-local", action="store_true")
    args = parser.parse_args()
    output = args.private_output.resolve()
    prohibited = (REPO_ROOT, args.behaviour_root.resolve(), args.eeg_root.resolve(), args.feature_archive.resolve().parent)
    if output.suffix != ".json" or any(output.is_relative_to(path) for path in prohibited):
        parser.error("write a .json file outside the repository and input directories")
    try:
        root = external_directory(args.behaviour_root)
        archive_path = args.feature_archive.resolve()
        external_directory(archive_path.parent)
        payload = read_archive(archive_path)
        doc = payload[0]
        key = doc["participant"], doc["condition"], doc["session"]
        eeg_root = external_directory(args.eeg_root)
        behaviour_meta = root / "users_demographics.json"
        eeg_meta = eeg_root / "users_demographics.json"
        if (not behaviour_meta.resolve().is_relative_to(root) or not eeg_meta.resolve().is_relative_to(eeg_root)
                or behaviour_meta.read_bytes() != eeg_meta.read_bytes()):
            raise ValueError("mismatched demographics releases")
        _, metadata = supported_recordings(BalladeerDataset(eeg_root))[key]
        _, released_header = supported_recordings(BalladeerDataset(root))[key]
        if metadata != released_header:
            raise ValueError("mismatched EEG headers")
        behaviour, _, _ = read_summary(behavioural_index(root)[key])
        eeg, coverage, _, reasons = eeg_vector(*payload, metadata)
        result = {"schema": SCHEMA, "observed_sample_coverage": coverage, "withheld_reasons": reasons}
        if not reasons:
            people = json.loads(behaviour_meta.read_text(encoding="utf-8-sig"))
            matches = [person for person in people if person["user"] == key[0]]
            age = matches[0].get("age") if len(matches) == 1 else None
            if type(age) not in (int, float) or not 6 <= age <= 18:
                raise ValueError("age outside research input domain")
            values = model_inputs(eeg[None, :], np.array([behaviour]), np.array([[age]]))
            with threadpool_limits(limits=1):
                models = load(args.bundle, trusted_local=args.trusted_local)
                predictions = predict_models(models, values)
            result["score_type"] = "uncalibrated_research_score"
            result["scores"] = {name: {"research_class": int(labels[0]), "positive_class_score": float(scores[0])}
                                for name, (labels, scores) in predictions.items()}
        with output.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, allow_nan=False)
            handle.write("\n")
    except (DatasetError, OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Matched inference failed ({type(exc).__name__}). Check local inputs and trust.\n")
    print("Wrote one private research inference response.")


if __name__ == "__main__":
    main()
