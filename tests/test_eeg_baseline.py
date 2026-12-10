"""Synthetic checks for assessment labels, participant splits, and scoring."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from qraftnet.eeg.features import FEATURES
from qraftnet.ingestion.balladeer import CGX_CHANNELS
from qraftnet.evaluation.eeg_baseline import assessment_target, baselines, evaluate, metrics, participant_splits


class EEGBaselineTests(unittest.TestCase):
    def setUp(self):
        self.groups = np.repeat(np.arange(12), 3)
        self.labels = np.repeat([0, 1] * 6, 3)

    def test_participant_folds_are_stratified_disjoint_and_reproducible(self):
        splits = participant_splits(self.labels, self.groups)
        self.assertEqual(len(splits), 5)
        seen = []
        for train, test in splits:
            self.assertFalse(set(self.groups[train]) & set(self.groups[test]))
            self.assertEqual(set(self.labels[test]), {0, 1})
            seen.extend(test)
        self.assertEqual(sorted(seen), list(range(len(self.groups))))
        again = participant_splits(self.labels, self.groups)
        for (train, test), (train_again, test_again) in zip(splits, again):
            np.testing.assert_array_equal(train, train_again)
            np.testing.assert_array_equal(test, test_again)

    def test_evaluator_rejects_participant_leakage(self):
        with self.assertRaisesRegex(ValueError, "^participant_overlap$"):
            evaluate(np.zeros((36, 1)), self.labels, self.groups, np.arange(36),
                     [(np.array([0, 3]), np.array([1, 4]))])

    def test_label_mapping_excludes_undetermined(self):
        outcomes = [assessment_target(value) for value in ("yes", "undetermined", "no")]
        self.assertEqual([x for x in outcomes if x is not None], [1, 0])
        with self.assertRaises(KeyError):
            assessment_target("adhd_referral")

    def test_cohort_audit_excludes_uncertain_and_keeps_comparison_yes(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "train_balladeer_eeg_baselines.py"
        with tempfile.TemporaryDirectory() as temporary:
            root, exports = Path(temporary) / "release", Path(temporary) / "features"
            root.mkdir()
            exports.mkdir()
            demographics = []
            for index, state in enumerate(("yes", "no", "undetermined")):
                person = f"fixture{index}"
                demographics.append({"user": person, "group": 2, "diagnosed": state, "age": 9 + index})
                session = root / person / "SlacklineLvl1" / "1"
                session.mkdir(parents=True)
                with (session / f"{person}_EEG_CGX_test.csv").open("w", newline="") as handle:
                    csv.writer(handle).writerow(
                        ["timestamps", "Packet Counter", *(f"{c}(uV)" for c in CGX_CHANNELS)])
                metadata = {"participant": person, "session": "1", "condition": "SlacklineLvl1",
                            "schema": 1, "features": FEATURES, "recording_row_eligible": True,
                            "metadata": {"device": "CGX Quick-32r", "rate_hz": 500,
                                         "scalp_channels": CGX_CHANNELS}}
                values = np.full((29, len(FEATURES)), np.nan)
                values[0, 0] = 1.
                np.savez(exports / f"{index}.npz", metadata=np.asarray(json.dumps(metadata)),
                         recording_median=values)
            (root / "users_demographics.json").write_text(json.dumps(demographics), encoding="utf-8")
            run = subprocess.run([sys.executable, "-B", str(script), "--dataset", str(root),
                                  "--feature-dir", str(exports), "--audit-only"],
                                 check=True, text=True, capture_output=True)
            self.assertNotIn("fixture0", run.stdout)
            report = json.loads(run.stdout)
            cohort, = report["strata"]
            self.assertEqual(cohort["exclusions"]["undetermined_assessment"], 1)
            self.assertEqual(cohort["classes"]["yes"]["recruitment"], {"comparison": 1})
            self.assertEqual(cohort["missing_cells"], 2 * (29 * len(FEATURES) - 1))
            self.assertEqual(cohort["skipped"], "fewer_than_two_participants_in_a_class")

    def test_inconsistent_or_insufficient_groups(self):
        with self.assertRaisesRegex(ValueError, "^inconsistent_participant_labels$"):
            participant_splits([0, 1], ["repeat", "repeat"])
        self.assertEqual(participant_splits([0, 0, 1], [1, 2, 3]), [])

    def test_fold_fit_handles_missing_and_all_missing_columns(self):
        pipeline = baselines()["logistic"]
        pipeline.fit([[1., np.nan], [3., np.nan], [np.nan, np.nan], [7., np.nan]], [0, 0, 1, 1])
        imputer = pipeline.named_steps["simpleimputer"]
        np.testing.assert_array_equal(imputer.statistics_, [3., 0.])
        self.assertTrue(np.isfinite(pipeline.predict_proba([[np.nan, 2000.]])).all())
        np.testing.assert_array_equal(imputer.statistics_, [3., 0.])

    def test_exact_binary_metrics(self):
        result = metrics([0, 0, 1, 1], [0, 1, 0, 1], [0.1, 0.6, 0.4, 0.9])
        self.assertEqual(result["confusion"], [[1, 1], [1, 1]])
        for name in ("accuracy", "balanced_accuracy", "precision", "recall", "specificity", "f1"):
            self.assertEqual(result[name], 0.5)
        self.assertEqual(result["auroc"], 0.75)
        self.assertEqual(metrics([0, 1], [0, 0], [0., 0.])["precision"], 0.)

    def test_models_return_grouped_and_recording_metrics(self):
        matrix = np.column_stack((self.labels, np.full(len(self.groups), np.nan)))
        ages = 7 + self.groups / 4
        result = evaluate(matrix, self.labels, self.groups, ages,
                          participant_splits(self.labels, self.groups))
        self.assertEqual(set(result), {"majority", "logistic", "svm", "random_forest", "age_only"})
        for values in result.values():
            self.assertEqual(np.sum(values["recording_pooled_oof"]["confusion"]), 36)
            self.assertEqual(np.sum(values["participant_pooled_oof"]["confusion"]), 12)
            self.assertEqual(len(values["participant_folds"]), 5)
