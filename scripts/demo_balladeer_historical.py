"""Print one matched historical BALLADEER example without exporting identifiers."""

import argparse
from contextlib import closing
from itertools import islice
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from audit_balladeer_robots_compatibility import FIELDS, read_summary
from balladeer_multimodal_data import pairing_inventory, read_behaviour
from qraftnet.acquisition.replay import ArchivedEEG, MAX_ROWS
from qraftnet.eeg.inference import STRATUM, _screen, load_research_bundle, summarize_completed_recording
from qraftnet.ingestion.balladeer import DatasetError


def historical_case(root, ordinal, bundle_path):
    behaviour, _ = read_behaviour(root)
    dataset, pairs = pairing_inventory(root, behaviour)
    matched = sorted(pairs.get(STRATUM[1:], ()), key=lambda entry: (entry[0].participant.key, entry[0].session_key))
    if not 1 <= ordinal <= len(matched):
        raise DatasetError("matched_case_ordinal_unavailable")
    recording, metadata, _ = matched[ordinal - 1]
    game = next(row for row in behaviour
                if (row.participant, row.session) == (recording.participant.key, recording.session_key))
    paths = [path for path in recording.path.parent.glob("*_GAME_DATA*.csv")
             if path.resolve().is_relative_to(dataset.root) and path.name.split("_", 1)[0] == game.participant]
    if len(paths) != 1:
        raise DatasetError("historical_game_file_ambiguous")
    original, _, _ = read_summary(paths[0])

    with closing(dataset.samples(recording)) as stream:
        samples = tuple(islice(stream, MAX_ROWS + 1))
    if not samples or len(samples) != metadata.expected_rows or len(samples) > MAX_ROWS:
        raise DatasetError("archived_recording_row_count_mismatch")
    elapsed = 0.0
    replay = ArchivedEEG(metadata, samples, token="local-demo", label=f"Historical case {ordinal:02}",
                         clock=lambda: elapsed)
    replay.connect()
    replay.start()
    elapsed = replay.duration_s
    packets = replay.read()
    if not replay.completed or len(packets) != len(samples):
        raise DatasetError("archived_replay_incomplete")
    summary = summarize_completed_recording(
        (packet.sample for packet in packets), metadata, condition=recording.condition, origin=replay.origin,
    )
    result = {
        "case": replay.label,
        "pairing": "Verified same participant, exact task and exact session folder; event-level alignment unverified",
        "task": recording.condition,
        "Historical BALLADEER Robot Game scores": [
            {"block": i, "missed_targets": missed, "incorrect_selections": incorrect, "work_speed": str(speed)}
            for i, (speed, missed, incorrect) in enumerate(zip(*(original[name] for name in FIELDS[:3])), 1)
        ],
        "EEG replay": {
            "source": replay.origin, "clock": "accelerated local replay check",
            "device": metadata.device, "sampling_hz": metadata.rate_hz, "channels": len(metadata.scalp_channels),
            "status": "completed", "samples": len(packets), "recorded_seconds": round(replay.duration_s, 3),
            "usable_windows": summary.quality.usable_windows,
            "usable_sample_coverage": round(summary.quality.coverage, 4),
            "feature_schema": summary.schema, "features_per_channel": len(summary.feature_names),
            "ordered_feature_count": summary.summary.median.size,
            "model_input_gate": list(_screen(summary)) or "passed",
        },
        "case predictions": {
            "status": "unavailable", "reason": "no trusted saved EEG bundle supplied",
            "held_out": "no saved case-level held-out prediction supplied",
            "behaviour_and_fusion": "no compatible saved estimators supplied; see separate aggregate evaluation",
        },
    }
    if bundle_path:
        try:
            model = load_research_bundle(bundle_path, trusted_local=True)
            prediction = model.predict(summary, age_years=game.age)
        except ValueError as error:
            result["case predictions"]["reason"] = str(error)
        else:
            result["case predictions"].update(
                status="inference example on the saved refit; held-out membership unverified",
                reason=None, target=prediction.target,
                eeg_uncalibrated_score=prediction.eeg_probability,
                age_only_comparator=prediction.age_probability,
                prevalence_comparator=prediction.prevalence_probability,
                eeg_withheld_reasons=prediction.withheld_reasons,
                uncertainty=prediction.uncertainty_status,
            )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--case", default=1, type=int, help="Ordinal in the locally sorted matched model stratum.")
    parser.add_argument("--trusted-bundle", type=Path, help="Previously generated local Phase 4.6 bundle only.")
    args = parser.parse_args()
    try:
        print(json.dumps(historical_case(args.dataset, args.case, args.trusted_bundle), indent=2, allow_nan=False))
    except DatasetError as error:
        print(json.dumps({"error": str(error)}))
        return 2
    except (OSError, KeyError, TypeError, ValueError):
        print(json.dumps({"error": "invalid_local_historical_input"}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
