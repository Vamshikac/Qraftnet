"""Recording-level research inference for the BALLADEER Robots EPOC X cohort."""
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
import math
from pathlib import Path
import platform
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.utils.validation import check_is_fitted

from qraftnet.contracts.eeg import Device, EEGMetadata
from qraftnet.eeg.features import FEATURES, RecordingFeatures, aggregate_recording, extract_window
from qraftnet.eeg.preprocessing import Coverage, Settings, assess
from qraftnet.evaluation.eeg_baseline import baselines
from qraftnet.ingestion.balladeer import EPOC_CHANNELS

CONDITION = "AttentionRobotsDesktop"
STRATUM = (CONDITION, Device.EPOC_X.value, 128, EPOC_CHANNELS)
FEATURE_SCHEMA = 1
MIN_WINDOWS = 3
MIN_COVERAGE = 0.90
SETTINGS = Settings(gap_s=1.5 / 128)
MODEL_NAMES = ("eeg_forest", "age_only", "prevalence")
TARGET = "released_balladeer_assessment_yes_vs_no"


@dataclass(frozen=True)
class SignalQuality:
    observed_samples: int
    usable_samples: int
    usable_windows: int

    @property
    def coverage(self) -> float | None:
        if (type(self.observed_samples) is int and type(self.usable_samples) is int
                and 0 <= self.usable_samples <= self.observed_samples and self.observed_samples > 0):
            return self.usable_samples / self.observed_samples
        return None


@dataclass(frozen=True)
class RecordingInput:
    metadata: EEGMetadata
    condition: str
    origin: str
    settings: Settings
    quality: SignalQuality
    summary: RecordingFeatures = field(repr=False)
    feature_names: tuple[str, ...] = FEATURES
    schema: int = FEATURE_SCHEMA
    level: str = "completed_recording"


@dataclass(frozen=True)
class InferenceResult:
    quality: SignalQuality
    eeg_probability: float | None
    age_probability: float | None
    prevalence_probability: float
    withheld_reasons: tuple[str, ...]
    uncertainty_interval: tuple[float, float] | None = None
    uncertainty_status: str = "individual_uncertainty_not_validated"
    target: str = TARGET


def _compatibility(metadata, condition, origin, settings):
    reasons = []
    if origin not in ("balladeer_release", "balladeer_lossless_replay"):
        reasons.append("unsupported_recording_origin")
    if (condition, metadata.device, metadata.rate_hz, metadata.scalp_channels) != STRATUM:
        reasons.append("condition_device_rate_or_channel_order_mismatch")
    if (metadata.units, metadata.reference, metadata.time_origin) != (
        "uV", "unverified", "emotiv_export_epoch"
    ):
        reasons.append("acquisition_metadata_mismatch")
    if settings != SETTINGS:
        reasons.append("preprocessing_settings_mismatch")
    return reasons


def summarize_completed_recording(samples, metadata, *, condition: str, origin: str,
                                  settings: Settings = SETTINGS) -> RecordingInput:
    """Process one finalized recording with the existing offline pipeline."""
    if reasons := _compatibility(metadata, condition, origin, settings):
        raise ValueError(",".join(reasons))
    coverage = Coverage()
    windows = [extract_window(window, metadata.rate_hz)
               for window in assess(samples, metadata, settings, coverage) if window.usable]
    shape = (0, len(metadata.scalp_channels), len(FEATURES))
    matrix = np.stack(windows) if windows else np.empty(shape)
    return RecordingInput(metadata, condition, origin, settings,
                          SignalQuality(coverage.rows, coverage.usable_samples, coverage.usable_windows),
                          aggregate_recording(matrix, MIN_WINDOWS))


def _screen(recording: RecordingInput) -> tuple[str, ...]:
    reasons = _compatibility(recording.metadata, recording.condition, recording.origin, recording.settings)
    if recording.level != "completed_recording":
        reasons.append("requires_completed_recording")
    if recording.schema != FEATURE_SCHEMA or recording.feature_names != FEATURES:
        reasons.append("feature_schema_or_order_mismatch")
    quality = recording.quality
    if quality.coverage is None:
        reasons.append("invalid_sample_counts")
    elif quality.coverage < MIN_COVERAGE:
        reasons.append("insufficient_sample_coverage")
    if type(quality.usable_windows) is not int or quality.usable_windows < MIN_WINDOWS:
        reasons.append("insufficient_usable_windows")
    elif quality.coverage is not None:
        width, step, _, _ = SETTINGS.dimensions(128)
        if width + step * (quality.usable_windows - 1) > quality.usable_samples:
            reasons.append("inconsistent_window_counts")
    shape = (len(EPOC_CHANNELS), len(FEATURES))
    values, counts = recording.summary.median, recording.summary.valid_window_counts
    if (not isinstance(values, np.ndarray) or not isinstance(counts, np.ndarray)
            or values.shape != shape or counts.shape != shape or values.dtype.kind not in "fiu"
            or counts.dtype.kind not in "iu"):
        reasons.append("invalid_feature_dimensions_or_type")
    else:
        if not np.isfinite(values).all():
            reasons.append("missing_or_nonfinite_features")
        if (counts < MIN_WINDOWS).any() or (type(quality.usable_windows) is int
                                          and (counts > quality.usable_windows).any()):
            reasons.append("invalid_feature_window_support")
    return tuple(reasons)


def fit_research_models(matrix, labels, ages):
    """Refit the fixed research models on the definite cohort, without evaluation."""
    matrix, labels, ages = np.asarray(matrix), np.asarray(labels), np.asarray(ages)
    if (labels.ndim != 1 or not np.array_equal(np.unique(labels), [0, 1])
            or matrix.shape != (len(labels), len(EPOC_CHANNELS) * len(FEATURES))
            or ages.shape != labels.shape or not np.isfinite(matrix).all()
            or not (np.isfinite(ages) & (ages > 0)).all()):
        raise ValueError("invalid_training_cohort")
    estimators = baselines()
    return {
        "eeg_forest": estimators["random_forest"].fit(matrix, labels),
        "age_only": estimators["age_only"].fit(ages[:, None], labels),
        "prevalence": DummyClassifier(strategy="prior").fit(np.zeros((len(labels), 1)), labels),
    }


def _probability(model, inputs) -> float:
    probability = float(model.predict_proba(inputs)[0, 1])
    if not math.isfinite(probability) or not 0 <= probability <= 1:
        raise ValueError("invalid_model_probability")
    return probability


class ResearchEEGInference:
    """Applies the saved model and independent controls to private research inputs."""

    def __init__(self, models):
        _validate_models(models)
        self._models = models

    def predict(self, recording: RecordingInput, *, age_years: float | None = None) -> InferenceResult:
        reasons = _screen(recording)
        eeg = None if reasons else _probability(self._models["eeg_forest"],
                                                recording.summary.median.reshape(1, -1))
        age = None
        if (recording.level == "completed_recording"
                and not _compatibility(recording.metadata, recording.condition, recording.origin, recording.settings)
                and isinstance(age_years, (int, float, np.integer, np.floating))
                and not isinstance(age_years, bool) and math.isfinite(age_years) and age_years > 0):
            age = _probability(self._models["age_only"], [[age_years]])
        return InferenceResult(recording.quality, eeg, age,
                               _probability(self._models["prevalence"], [[0.0]]), reasons)


def _validate_models(models):
    if not isinstance(models, dict) or set(models) != set(MODEL_NAMES):
        raise ValueError("invalid_model_set")
    for name, size in zip(MODEL_NAMES, (len(EPOC_CHANNELS) * len(FEATURES), 1, None)):
        model = models[name]
        check_is_fitted(model)
        if (size is not None and model.n_features_in_ != size) or not np.array_equal(model.classes_, [0, 1]):
            raise ValueError("invalid_model_shape_or_class_order")


def _contract():
    return {
        "schema": 1, "feature_schema": FEATURE_SCHEMA, "target": TARGET,
        "stratum": [*STRATUM[:3], list(EPOC_CHANNELS)], "level": "completed_recording",
        "features": list(FEATURES), "settings": asdict(SETTINGS),
        "minimum_windows": MIN_WINDOWS, "minimum_coverage": MIN_COVERAGE,
        "versions": {"python": platform.python_version(), **{
            name: version(name) for name in ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")
        }},
    }


def save_research_bundle(models, directory: Path, *, class_counts: tuple[int, int]) -> Path:
    """Atomically publish a new local artifact without overwriting any prior fit."""
    _validate_models(models)
    if len(class_counts) != 2 or any(type(value) is not int or value < 1 for value in class_counts):
        raise ValueError("invalid_training_class_counts")
    directory = directory.resolve()
    if any((parent / ".git").exists() for parent in (directory, *directory.parents)):
        raise ValueError("artifact_directory_must_be_outside_git")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / f"robots-epoc-x-{uuid4().hex}.qraft-eeg-model"
    pending = path.with_suffix(".partial")
    payload = BytesIO()
    joblib.dump(models, payload, compress=3)
    data = payload.getvalue()
    manifest = {"contract": _contract(), "class_counts_no_yes": class_counts, "sha256": sha256(data).hexdigest()}
    try:
        with pending.open("xb") as handle, ZipFile(handle, "w") as bundle:
            bundle.writestr("manifest.json", json.dumps(manifest, sort_keys=True, allow_nan=False))
            bundle.writestr("models.joblib", data)
        pending.rename(path)
    finally:
        pending.unlink(missing_ok=True)
    return path


def load_research_bundle(path: Path, *, trusted_local: bool = False) -> ResearchEEGInference:
    """Load only a caller-verified local artifact. Joblib can execute code."""
    if trusted_local is not True:
        raise ValueError("artifact_requires_trusted_local_source")
    try:
        with ZipFile(path) as bundle:
            if sorted(bundle.namelist()) != ["manifest.json", "models.joblib"]:
                raise ValueError("invalid_artifact_members")
            manifest = json.loads(bundle.read("manifest.json"))
            if not isinstance(manifest, dict) or manifest.get("contract") != _contract():
                raise ValueError("artifact_contract_or_environment_mismatch")
            data = bundle.read("models.joblib")
            if sha256(data).hexdigest() != manifest.get("sha256"):
                raise ValueError("artifact_checksum_mismatch")
    except (OSError, BadZipFile, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("unreadable_research_artifact") from error
    try:
        return ResearchEEGInference(joblib.load(BytesIO(data)))
    except Exception as error:
        raise ValueError("invalid_serialized_research_models") from error
