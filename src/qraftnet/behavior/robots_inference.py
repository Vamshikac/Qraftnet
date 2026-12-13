"""Fit and load an explicitly trusted, local-only Robots research bundle."""
from importlib.metadata import version
from pathlib import Path
import platform

import joblib

from qraftnet.behavior.robots import BLOCKS, SCHEMA
from qraftnet.evaluation.robots_baseline import estimators

REPO = Path(__file__).resolve().parents[3]
DEPENDENCIES = ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl")


def versions():
    return {"python": platform.python_version(), **{key: version(key) for key in DEPENDENCIES}}


def private_bundle_path(path):
    path = path.resolve()
    if path.is_relative_to(REPO) or path.suffix != ".joblib":
        raise ValueError("a .joblib bundle must be located outside the repository")
    return path


def save_bundle(path, model_name, matrix, labels):
    path = private_bundle_path(path)
    model = estimators()[model_name].fit(matrix, labels)
    bundle = {"schema": SCHEMA, "columns": BLOCKS, "versions": versions(),
              "model_name": model_name, "model": model}
    # Exclusive creation protects an existing private artifact on repeat runs.
    with path.open("xb") as handle:
        try:
            joblib.dump(bundle, handle)
        except Exception:
            handle.close()
            path.unlink()
            raise
    return model


def load_bundle(path, *, trusted_local=False):
    if not trusted_local:
        raise ValueError("explicit trust is required for local Joblib artifacts")
    bundle = joblib.load(private_bundle_path(path))
    if (bundle["schema"] != SCHEMA or bundle["columns"] != BLOCKS
            or bundle["versions"] != versions() or bundle["model_name"] not in estimators()
            or list(bundle["model"].classes_) != [0, 1]
            or bundle["model"].n_features_in_ != len(BLOCKS)):
        raise ValueError("incompatible Robots research bundle")
    return bundle["model"], bundle["model_name"]
