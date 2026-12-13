"""Exact-session research cohort for the original BALLADEER Robots EEG stratum."""
from collections import Counter
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

import numpy as np
import scipy

from qraftnet.behavior.robots import BLOCKS, read_summary
from qraftnet.eeg.features import FEATURES
from qraftnet.eeg.inference import MIN_COVERAGE, MIN_WINDOWS, SETTINGS, STRATUM, SignalQuality
from qraftnet.evaluation.eeg_baseline import assessment_target
from qraftnet.ingestion.balladeer import BalladeerDataset

REPO = Path(__file__).resolve().parents[3]
SCHEMA = "balladeer-robots-epoc-x-session-v1"
CONDITION, DEVICE, RATE, CHANNELS = STRATUM
SPECTRAL = tuple(name for name in FEATURES if name.endswith(("power_uv2", "relative_power"))) + ("theta_beta_ratio",)
FEATURE_INDEX = [FEATURES.index(name) for name in SPECTRAL]
EEG_COLUMNS = tuple(f"{channel}:{name}" for channel in CHANNELS for name in SPECTRAL)


@dataclass(frozen=True)
class MatchedRow:
    participant: str = field(repr=False)
    target: int
    age: float
    eeg: np.ndarray = field(repr=False, compare=False)
    behaviour: tuple = field(repr=False)
    eeg_quality: float | None = field(default=None, repr=False)


def external_directory(path):
    result = path.resolve()
    if result.is_relative_to(REPO) or not result.is_dir():
        raise ValueError("requires a local directory outside Git")
    return result


def session_key(recording):
    return recording.participant.key, recording.condition, recording.session_key


def supported_recordings(dataset):
    result = {}
    for recording in dataset.inventory().recordings:
        if (recording.condition, recording.device) != (CONDITION, DEVICE):
            continue
        metadata = dataset.metadata(recording)
        if (recording.condition, metadata.device, metadata.rate_hz, metadata.scalp_channels) == STRATUM:
            key = session_key(recording)
            if key in result:
                raise ValueError("duplicate EEG session")
            result[key] = recording, metadata
    return result


def behavioural_index(root):
    root = external_directory(root)
    sessions = {}
    for path in sorted(root.glob(f"*/{CONDITION}/*/*GAME_DATA*.csv")):
        key = path.relative_to(root).parts[:3]
        if (not path.resolve().is_relative_to(root) or key in sessions
                or key[0] != path.name.split("_", 1)[0]
                or not key[2].isascii() or not key[2].isdecimal()):
            raise ValueError("invalid or ambiguous behaviour session")
        sessions[key] = path
    return sessions


def read_archive(path):
    with np.load(path, allow_pickle=False) as archive:
        return (json.loads(archive["metadata"].item()), json.loads(archive["recording_qc"].item()),
                archive["recording_median"], archive["valid_window_counts"])


def eeg_vector(doc, qc, values, counts, metadata):
    expected = asdict(metadata)
    expected["scalp_channels"] = list(expected["scalp_channels"])
    expected["auxiliary_columns"] = list(expected["auxiliary_columns"])
    if (metadata.device != DEVICE or metadata.rate_hz != RATE or metadata.scalp_channels != CHANNELS
            or doc["condition"] != CONDITION or doc["metadata"] != expected
            or doc["settings"] != asdict(SETTINGS) or doc["schema"] != 1
            or tuple(doc["features"]) != FEATURES or doc["minimum_windows"] != MIN_WINDOWS
            or doc["numpy_version"] != np.__version__ or doc["scipy_version"] != scipy.__version__):
        raise ValueError("incompatible EEG feature provenance")
    shape = len(CHANNELS), len(FEATURES)
    if (values.shape != shape or counts.shape != shape
            or values.dtype.kind not in "fiu" or counts.dtype.kind not in "iu"):
        raise ValueError("invalid EEG feature layout")
    quality = SignalQuality(qc["rows"], qc["usable_samples"], qc["usable_windows"])
    if (quality.coverage is None or (metadata.expected_rows is not None and quality.observed_samples != metadata.expected_rows)
            or type(quality.usable_windows) is not int or type(qc["windows"]) is not int
            or not 0 <= quality.usable_windows <= qc["windows"]
            or (counts < 0).any() or (counts > quality.usable_windows).any()):
        raise ValueError("invalid or incomplete EEG sample counts")
    spectra = values[:, FEATURE_INDEX]
    support = counts[:, FEATURE_INDEX]
    missing = int(spectra.size - np.isfinite(spectra).sum())
    reasons = []
    if quality.coverage < MIN_COVERAGE:
        reasons.append("coverage_below_90_percent")
    if quality.usable_windows < MIN_WINDOWS or not doc["recording_row_eligible"]:
        reasons.append("insufficient_usable_windows_or_summary")
    if missing or (support < MIN_WINDOWS).any():
        reasons.append("missing_or_unsupported_spectral_cells")
    return spectra.ravel(), quality.coverage, missing, reasons


def load_cohort(behaviour_root, eeg_root, feature_dir):
    raw = BalladeerDataset(external_directory(eeg_root))
    behaviour_root = external_directory(behaviour_root)
    feature_dir = external_directory(feature_dir)
    if feature_dir.is_relative_to(raw.root) or feature_dir.is_relative_to(behaviour_root):
        raise ValueError("feature exports must be outside both dataset roots")
    metadata_path = behaviour_root / "users_demographics.json"
    raw_metadata = raw.root / "users_demographics.json"
    if any(not path.resolve().is_relative_to(root) for path, root in (
        (metadata_path, behaviour_root), (raw_metadata, raw.root)
    )) or metadata_path.read_bytes() != raw_metadata.read_bytes():
        raise ValueError("dataset demographics copies differ")
    demographics = {row["user"]: row for row in json.loads(metadata_path.read_text(encoding="utf-8-sig"))}
    expected = supported_recordings(BalladeerDataset(behaviour_root))
    recordings = supported_recordings(raw)
    if not expected or set(expected) != set(recordings) or any(
        metadata != expected[key][1] for key, (_, metadata) in recordings.items()
    ):
        raise ValueError("raw EEG inventory is incomplete or disagrees with released headers")
    behaviour = behavioural_index(behaviour_root)
    archives = {}
    for path in sorted(feature_dir.glob("*.npz")):
        if not path.resolve().is_relative_to(feature_dir):
            raise ValueError("feature archive path escapes directory")
        payload = read_archive(path)
        doc = payload[0]
        key = doc["participant"], doc["condition"], doc["session"]
        if key not in recordings or key in archives:
            raise ValueError("unmatched or duplicate EEG feature archive")
        archives[key] = payload
    if not archives:
        raise ValueError("no EEG recording summaries")

    pairs = sorted(recordings.keys() & behaviour.keys())
    rows, coverage, seen = [], [], set()
    excluded, qc_reasons, flags, pair_labels = Counter(), Counter(), Counter(), Counter()
    channel_unavailable = Counter()
    missing_cells = total_cells = 0
    for key in pairs:
        recording, metadata = recordings[key]
        target = assessment_target(recording.participant.assessment)
        pair_labels[recording.participant.assessment.value] += 1
        blocks, _, _ = read_summary(behaviour[key])
        data = demographics[key[0]]
        age = data.get("age")
        reasons = []
        if key not in archives:
            reasons.append("no_recording_summary")
            eeg = None
        else:
            payload = archives[key]
            eeg, ratio, missing, reasons = eeg_vector(*payload, metadata)
            coverage.append(ratio)
            missing_cells += missing
            total_cells += len(eeg)
            counts = payload[3][:, FEATURE_INDEX]
            flags.update(payload[1]["channel_reasons"])
            channel_unavailable.update(channel for channel, support in zip(CHANNELS, counts)
                                       if (support < MIN_WINDOWS).any())
        qc_reasons.update(reasons)
        if target is None:
            excluded["undetermined_assessment"] += 1
        elif type(age) not in (int, float) or not 6 <= age <= 18:
            excluded["missing_or_ineligible_age"] += 1
        elif reasons:
            excluded[reasons[0]] += 1
        elif key[0] in seen:
            raise ValueError("multiple eligible sessions per participant")
        else:
            seen.add(key[0])
            # Discount usable-window coverage by channel support within those windows.
            support = float(counts.min(axis=1).mean() / payload[1]["usable_windows"])
            rows.append(MatchedRow(key[0], target, float(age), eeg, blocks, ratio * support))

    audit = {
        "stratum": {"task": CONDITION, "device": DEVICE, "rate_hz": RATE, "channel_order": CHANNELS},
        "raw_recordings": len(recordings), "feature_archives": len(archives),
        "behaviour_sessions": len(behaviour), "exact_same_folder_pairs": len(pairs),
        "pairs_by_assessment": pair_labels, "exclusions_sequential": excluded,
        "paired_qc_flags_nonexclusive": qc_reasons, "paired_window_channel_flags": flags,
        "paired_channel_insufficient_support": {channel: channel_unavailable[channel] for channel in CHANNELS},
        "paired_spectral_cells": total_cells, "paired_missing_spectral_cells": missing_cells,
        "paired_coverage_min_median_max": [float(x) for x in (min(coverage), np.median(coverage), max(coverage))],
        "eligible_sessions": len(rows), "eligible_participants": len(seen),
        "eligible_no": sum(row.target == 0 for row in rows),
        "eligible_yes": sum(row.target == 1 for row in rows),
        "quality_gate": {"minimum_coverage": MIN_COVERAGE, "minimum_windows": MIN_WINDOWS,
                         "complete_supported_spectral_features": True},
    }
    return rows, audit


def model_inputs(eeg, behaviour, age):
    return {
        "age_only": age,
        "eeg_only": eeg,
        "behaviour_only": behaviour,
        "eeg_behaviour": np.column_stack([eeg, behaviour]),
        "behaviour_age": np.column_stack([behaviour, age]),
        "eeg_behaviour_age": np.column_stack([eeg, behaviour, age]),
    }
