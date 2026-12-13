"""Synthetic coverage for original Robots ingestion, grouped evaluation and inference."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from threadpoolctl import threadpool_limits

from qraftnet.behavior.robots import BLOCKS, HITS, TASK, read_cohort, read_summary
from qraftnet.behavior.robots_inference import load_bundle, save_bundle
from qraftnet.evaluation.robots_baseline import evaluate, scores, split_cohort


def export(path, *, hits=False, overrides=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {key: 1 for key in BLOCKS}
    record["velocidadTrabajoBloque1"] = 1.25
    record["maxBots"] = json.dumps(list(range(14)))
    if hits:
        record.update(dict.fromkeys(HITS, 2))
    record.update(overrides or {})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(record))
        writer.writeheader()
        writer.writerow(record)


class RobotsIngestionTests(unittest.TestCase):
    def test_original_fields_and_rejection_with_generic_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.csv"
            export(path, hits=True)
            blocks, hits, row_progress = read_summary(path)
            self.assertEqual((len(blocks), blocks[0], hits, row_progress),
                             (12, 1.25, (2, 2, 2, 2), tuple(range(14))))
            export(path, overrides={"aciertosBloque1": 2})
            with self.assertRaisesRegex(ValueError, "^invalid original Attention Robots summary$"):
                read_summary(path)
            export(path, overrides={"velocidadTrabajoBloque1": "nan"})
            with self.assertRaises(ValueError):
                read_summary(path)

    def test_cohort_filters_undetermined_and_age_and_rejects_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            metadata = [
                {"user": "fictional-1", "age": 10, "diagnosed": "yes"},
                {"user": "fictional-2", "age": 11, "diagnosed": "no"},
                {"user": "fictional-3", "age": 12, "diagnosed": "undetermined"},
                {"user": "fictional-4", "age": None, "diagnosed": "no"},
            ]
            (root / "users_demographics.json").write_text(json.dumps(metadata), encoding="utf-8")
            for row in metadata:
                export(root / row["user"] / TASK / "123" / "GAME_DATA.csv")
            rows = read_cohort(root)
            self.assertEqual([row.target for row in rows], [1, 0])
            self.assertEqual([row.hits for row in rows], [None, None])
            export(root / metadata[0]["user"] / TASK / "456" / "GAME_DATA.csv")
            with self.assertRaisesRegex(ValueError, "ambiguous participant"):
                read_cohort(root)


class RobotsEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.groups = np.repeat(np.arange(12), 2)
        self.labels = np.repeat([0] * 6 + [1] * 6, 2)
        self.matrix = np.random.default_rng(43).normal(size=(24, 12))

    def test_reproducible_participant_grouped_splits_and_metrics(self):
        splits = split_cohort(self.labels, self.groups)
        repeated = split_cohort(self.labels, self.groups)
        for (train, test), (again_train, again_test) in zip(splits, repeated):
            self.assertFalse(set(self.groups[train]) & set(self.groups[test]))
            np.testing.assert_array_equal(train, again_train)
            np.testing.assert_array_equal(test, again_test)
        with threadpool_limits(limits=1):
            report = evaluate(self.matrix, self.labels, BLOCKS, splits, balanced=True)
        self.assertEqual(set(report), {"dummy", "logistic", "random_forest", "svm", "gradient_boosting"})
        for model in report.values():
            self.assertEqual(np.sum(model["pooled_confusion"]), len(self.labels))
            self.assertEqual(len(model["folds"]), 5)
        self.assertEqual(report["dummy"]["summary"]["auroc"]["mean"], 0.5)

    def test_private_round_trip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.joblib"
            model = save_bundle(path, "logistic", self.matrix, self.labels)
            with self.assertRaisesRegex(ValueError, "explicit trust"):
                load_bundle(path)
            loaded, name = load_bundle(path, trusted_local=True)
            self.assertEqual(name, "logistic")
            np.testing.assert_array_equal(scores(model, self.matrix)[0], scores(loaded, self.matrix)[0])
            with self.assertRaises(FileExistsError):
                save_bundle(path, "logistic", self.matrix, self.labels)


if __name__ == "__main__":
    unittest.main()
