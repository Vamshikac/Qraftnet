"""Synthetic checks for calibration and paired EEG evaluation."""
import unittest

import numpy as np

from qraftnet.eeg.features import FEATURES
from qraftnet.evaluation.eeg_model_detail import calibration, evaluate_detail, paired_intervals, subset_scores


class DetailedEEGTests(unittest.TestCase):
    def test_reliability_bin_edges_and_brier(self):
        report = calibration([0, 0, 1, 1], [0., .2, .8, 1.])
        self.assertAlmostEqual(report["brier"], .02)
        self.assertEqual([row[:2] for row in report["curve"]], [[0, 1], [1, 1], [4, 2]])
        with self.assertRaises(ValueError):
            calibration([0, 1], [.2, 2.])

    def test_paired_identical_predictions_have_zero_difference(self):
        y = np.arange(12) % 2
        p = np.linspace(.1, .9, len(y))
        result = paired_intervals(y, p, p)
        self.assertEqual(result["delta_auc"], [0., 0., 0.])
        self.assertEqual(result["delta_brier"], [0., 0., 0.])
        self.assertIsNone(paired_intervals(y[:6], p[:6], p[:6]))

    def test_small_sensitivity_subgroup_reports_counts(self):
        result = subset_scores(np.array([0, 0, 1]), {}, np.ones(3, dtype=bool))
        self.assertEqual(result, {"class_counts": [2, 1], "metrics": None})

    def test_nested_calibration_and_ablation_complete(self):
        rng = np.random.default_rng(45)
        labels = np.arange(16) % 2
        groups = np.arange(16)
        x = rng.normal(size=(16, len(FEATURES)))
        result = evaluate_detail(x, labels, groups, np.arange(16) / 2 + 7, np.full(16, .95))
        self.assertIn("eeg_svm_sigmoid", result["models"])
        self.assertEqual(len(result["ablation_vs_full"]), 4)
        self.assertEqual(sum(sum(row) for row in result["models"]["age"]["confusion"]), 16)
        with self.assertRaisesRegex(ValueError, "one_recording_per_participant"):
            evaluate_detail(x, labels, groups // 2, groups, np.ones(16))
