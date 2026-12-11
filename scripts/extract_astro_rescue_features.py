"""Extract local behaviour features from an Astro Rescue demo log."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from qraftnet.behavior.features import extract_behavior_features


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demo", type=Path, help="Local schema 2 or 3 demo JSON")
    args = parser.parse_args()
    try:
        features = extract_behavior_features(json.loads(args.demo.read_text(encoding="utf-8-sig")))
        print(json.dumps(features, indent=2, allow_nan=False))
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(2, f"Cannot extract Astro Rescue features: {error}\n")


if __name__ == "__main__":
    main()
