"""Synthetic regression checks for the Robots matched-session evaluation."""
from dataclasses import asdict
from pathlib import Path
import tempfile
import unittest

import numpy as np
import scipy
from threadpoolctl import threadpool_limits

from qraftnet.contracts.eeg import Device, EEGMetadata
from qraftnet.eeg.features import FEATURES
from qraftnet.evaluation.robots_matched import (
    CHANNELS, CONDITION, EEG_COLUMNS, MatchedRow, SETTINGS, behavioural_index, eeg_vector,
)
from qraftnet.evaluation.robots_matched_bundle import load, save
from qraftnet.evaluation.robots_matched_models import (
    _bootstrap_fold, evaluate_matches, fit_models, inputs_for, predict_models, quality_guided_scores,
)


class MatchTests(unittest.TestCase):
    def test_behaviour_key_contains_task_and_exact_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / "synthetic" / CONDITION / "123"
            parent.mkdir(parents=True)
            original = parent / "synthetic_GAME_DATA.csv"
            original.touch()
            self.assertEqual(behavioural_index(root), {("synthetic", CONDITION, "123"): original})
            (parent / "synthetic_GAME_DATA_2.csv").touch()
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                behavioural_index(root)

    def test_archive_schema_quality_and_channel_support(self):
        meta = EEGMetadata(Device.EPOC_X, 128, CHANNELS, (), 14, 1500, "emotiv_export_epoch")
        header = asdict(meta)
        header["scalp_channels"], header["auxiliary_columns"] = list(CHANNELS), []
        doc = {
            "condition": CONDITION, "metadata": header, "settings": asdict(SETTINGS), "schema": 1,
            "features": FEATURES, "minimum_windows": 3, "numpy_version": np.__version__,
            "scipy_version": scipy.__version__, "recording_row_eligible": True,
        }
        qc = {"rows": 1500, "usable_samples": 1470, "windows": 5, "usable_windows": 4}
        values = np.ones((14, len(FEATURES)))
        counts = np.full(values.shape, 4)
        vector, coverage, missing, reasons = eeg_vector(doc, qc, values, counts, meta)
        self.assertEqual((vector.size, coverage, missing, reasons), (len(EEG_COLUMNS), 0.98, 0, []))
        values[0, 0] = np.nan
        counts[0, 0] = 2
        self.assertEqual(eeg_vector(doc, qc | {"usable_samples": 1300}, values, counts, meta)[2:],
                         (1, ["coverage_below_90_percent", "missing_or_unsupported_spectral_cells"]))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            eeg_vector(doc, qc | {"rows": 800, "usable_samples": 750}, values, counts, meta)
        with self.assertRaisesRegex(ValueError, "provenance"):
            eeg_vector(doc | {"features": FEATURES[::-1]}, qc, values, counts, meta)

    def test_bootstrap_uses_ties_and_shared_draws(self):
        scores = np.array([0.2, 0.7, 0.2, 0.8])
        predictions = (scores >= 0.5).astype(int)
        positive = np.array([[1, 2]])
        negative = np.array([[0, 3]])
        report = _bootstrap_fold(predictions, scores, positive, negative)
        self.assertEqual(report["auroc"][0], 0.375)
        self.assertEqual(report["balanced_accuracy"][0], 0.5)

    def test_quality_guided_blend_has_fixed_endpoints_and_validates_quality(self):
        behaviour = np.array([0.8, 0.8, 0.8])
        eeg = np.array([0.2, 0.2, 0.2])
        np.testing.assert_allclose(quality_guided_scores(behaviour, eeg, np.array([0, 0.5, 1])),
                                   [0.8, 0.6, 0.5])
        with self.assertRaisesRegex(ValueError, "reliability"):
            quality_guided_scores(behaviour, eeg, np.array([0, np.nan, 1]))

    def test_all_models_share_held_out_population_and_local_refit_round_trips(self):
        rng = np.random.default_rng(7)
        rows = [MatchedRow(f"synthetic-{i}", i % 2, 8 + i % 7,
                           rng.random(len(EEG_COLUMNS)), tuple(rng.random(12)), 0.95) for i in range(20)]
        with threadpool_limits(limits=1):
            report = evaluate_matches(rows)
            self.assertEqual(len(report["models"]), 8)
            guided = evaluate_matches(rows, quality_guided=True)
            self.assertEqual(guided["fold_support"], report["fold_support"])
            self.assertEqual({name: guided["models"][name] for name in report["models"]}, report["models"])
            self.assertEqual(sum(map(sum, guided["models"]["quality_guided_fusion"]["pooled_confusion"])), 20)
            self.assertEqual(sum(fold["test_yes"] for fold in report["fold_support"]), 10)
            for model in report["models"].values():
                matrix = np.array(model["pooled_confusion"])
                np.testing.assert_array_equal(matrix.sum(axis=1), [10, 10])
                self.assertEqual(len(model["folds"]), 5)
            inputs = inputs_for(rows)
            models = fit_models(inputs, np.array([row.target for row in rows]))
            expected = predict_models(models, inputs)
            with tempfile.TemporaryDirectory() as tmp:
                bundle = Path(tmp) / "synthetic.joblib"
                save(bundle, models)
                with self.assertRaisesRegex(ValueError, "explicit trust"):
                    load(bundle)
                actual = predict_models(load(bundle, trusted_local=True), inputs)
            for name, result in actual.items():
                np.testing.assert_array_equal(result, expected[name])


if __name__ == "__main__":
    unittest.main()
