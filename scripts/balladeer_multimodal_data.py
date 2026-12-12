"""Read verified BALLADEER Robots summaries and prepare private EEG archives."""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import dataclass, field
from decimal import InvalidOperation
import json
import math

from audit_balladeer_robots_compatibility import FIELDS, TOLERANCE, read_summary
from extract_balladeer_eeg_features import inspect, output_directory
from qraftnet.eeg.preprocessing import Settings
from qraftnet.evaluation.eeg_baseline import assessment_target
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError

CONDITION = "AttentionRobotsDesktop"


@dataclass(frozen=True)
class Behaviour:
    participant: str = field(repr=False)
    session: str = field(repr=False)
    target: int
    age: float
    values: tuple[float, ...] = field(repr=False)
    hits: tuple[float, ...] | None = field(repr=False)


def read_behaviour(root):
    dataset = BalladeerDataset(root)
    demographics = json.loads((dataset.root / "users_demographics.json").read_text(encoding="utf-8-sig"))
    people = {entry["user"]: entry for entry in demographics}
    if len(people) != len(demographics):
        raise DatasetError("duplicate_participant_demographics")
    audit = Counter()
    candidates = defaultdict(list)
    pattern = f"*/{CONDITION}/*/*_GAME_DATA*.csv"
    for path in sorted(dataset.root.glob(pattern)):
        audit["summaries_found"] += 1
        participant, _, session, _ = path.relative_to(dataset.root).parts
        if (not path.resolve().is_relative_to(dataset.root) or participant not in people
                or not session.isascii() or not session.isdecimal()
                or path.name.split("_", 1)[0] != participant):
            audit["invalid_summary_identity"] += 1
            continue
        try:
            groups, positions, _ = read_summary(path)
        except (OSError, UnicodeError, csv.Error, KeyError, TypeError, ValueError, InvalidOperation, StopIteration):
            audit["invalid_summary_values"] += 1
            continue
        if any(abs(3 * speed - sum(positions[index:index + 3])) > 3 * TOLERANCE
               for speed, index in zip(groups[FIELDS[0]], (1, 4, 7, 10))):
            audit["working_speed_integrity_mismatch"] += 1
            continue
        candidates[participant].append((session, groups))
    rows = []
    for participant, visits in candidates.items():
        if len(visits) != 1:
            audit["participants_with_ambiguous_summaries"] += 1
            continue
        session, groups = visits[0]
        label = assessment_target(people[participant]["diagnosed"])
        audit["verified_summary_participants"] += 1
        if label is None:
            audit["undetermined_assessment"] += 1
            continue
        age = people[participant].get("age")
        age = float(age) if type(age) in (int, float) and math.isfinite(age) and age > 0 else math.nan
        values = tuple(float(value) for name in FIELDS[:3] for value in groups[name])
        hits = tuple(float(value) for value in groups[FIELDS[-1]]) if FIELDS[-1] in groups else None
        rows.append(Behaviour(participant, session, label, age, values, hits))
    return rows, dict(audit)


def pairing_inventory(root, behaviour):
    dataset = BalladeerDataset(root)
    eligible = {(row.participant, row.session): row.target for row in behaviour}
    groups = defaultdict(list)
    for recording in dataset.inventory().recordings:
        key = (recording.participant.key, recording.session_key)
        if recording.condition == CONDITION and key in eligible:
            metadata = dataset.metadata(recording)
            stratum = (str(metadata.device), metadata.rate_hz, metadata.scalp_channels)
            groups[stratum].append((recording, metadata, eligible[key]))
    return dataset, groups


def prepare_eeg_features(root, private_parent, workers, behaviour):
    dataset, groups = pairing_inventory(root, behaviour)
    destination = output_directory(private_parent, dataset.root)
    jobs = [(dataset.root, recording, metadata, destination, True)
            for entries in groups.values() for recording, metadata, _ in entries]
    failures = Counter()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for _, error in pool.map(inspect, jobs):
            if error is not None:
                failures[error] += 1
    return destination, len(jobs), dict(failures)


def check_provenance(document, metadata):
    """Use only recording medians built with the current Phase 4 technical settings."""
    written = document["metadata"]
    if (Settings(**document["settings"]) != Settings.for_device(metadata) or document["minimum_windows"] != 3
            or written["units"] != metadata.units or written["reference"] != metadata.reference
            or written["time_origin"] != metadata.time_origin):
        raise DatasetError("recording_feature_provenance_mismatch")
