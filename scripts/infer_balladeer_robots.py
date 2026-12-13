"""Score one original Attention Robots export to a private local JSON file."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from qraftnet.behavior.robots import SCHEMA, read_summary
from qraftnet.behavior.robots_inference import load_bundle
from qraftnet.evaluation.robots_baseline import scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--private-output", type=Path, required=True)
    parser.add_argument("--trusted-local", action="store_true", help="Only use with a trusted, locally generated bundle")
    args = parser.parse_args()
    output = args.private_output.resolve()
    source = args.summary.resolve()
    if (output.is_relative_to(REPO_ROOT) or output.suffix != ".json"
            or output.parent == source.parent or source.is_relative_to(REPO_ROOT)):
        parser.error("input must be external and output must be a private .json outside the repository and source directory")
    try:
        blocks, _, _ = read_summary(source)
        model, name = load_bundle(args.bundle, trusted_local=args.trusted_local)
        values = np.asarray([blocks], dtype=float)
        score, kind = scores(model, values)
        result = {
            "schema": SCHEMA, "model": name, "research_class": int(model.predict(values)[0]),
            "positive_class_score": float(score[0]), "score_type": kind,
        }
        with output.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2, allow_nan=False)
            handle.write("\n")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(1, f"Robots inference failed ({type(exc).__name__}). Check local inputs and trust.\n")
    print("Wrote one research score to the private output.")


if __name__ == "__main__":
    main()
