"""Local research bundle for the fixed matched-session models."""
import joblib

from qraftnet.behavior.robots import BLOCKS
from qraftnet.behavior.robots_inference import private_bundle_path, versions
from qraftnet.evaluation.robots_matched import EEG_COLUMNS, SCHEMA


def _manifest():
    return {"schema": SCHEMA, "eeg_columns": EEG_COLUMNS, "behaviour_columns": BLOCKS, "versions": versions()}


def save(path, models):
    path = private_bundle_path(path)
    with path.open("xb") as handle:
        try:
            joblib.dump({"manifest": _manifest(), "models": models}, handle)
        except Exception:
            handle.close()
            path.unlink()
            raise


def load(path, *, trusted_local=False):
    if not trusted_local:
        raise ValueError("explicit trust is required for a local Joblib model")
    doc = joblib.load(private_bundle_path(path))
    if doc["manifest"] != _manifest():
        raise ValueError("matched model schema or environment differs")
    return doc["models"]
