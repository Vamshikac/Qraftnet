from contextlib import redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from sklearn.base import BaseEstimator

from qraftnet.evaluation.multimodal import (
    BEHAVIOUR_ORIGIN, EEG_ORIGIN, cohort_splits, fuse_probabilities, oof_probability, score_report,
)

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from balladeer_multimodal_data import Behaviour, CONDITION, FIELDS, pairing_inventory, read_behaviour
from balladeer_multimodal_report import behaviour_report, _stress_tests


class ParticipantLeakageProbe(BaseEstimator):
    def fit(self, rows, labels):
        self.seen_ = set(rows[:, 0])
        return self

    def predict_proba(self, rows):
        if self.seen_.intersection(rows[:, 0]):
            raise AssertionError("held-out participant was seen in fit")
        return np.full((len(rows), 2), .5)


class BalladeerMultimodalTests(unittest.TestCase):
    def test_oof_fit_never_receives_held_out_people(self):
        groups = np.arange(20)
        labels = groups % 2
        splits = cohort_splits(labels, groups)
        result = oof_probability(ParticipantLeakageProbe(), groups[:, None], labels, groups, splits)
        np.testing.assert_array_equal(result, .5)
        with self.assertRaisesRegex(ValueError, "participant_overlap"):
            oof_probability(ParticipantLeakageProbe(), groups[:, None], labels, groups,
                            [(np.arange(20), np.array([0]))])
        with self.assertRaisesRegex(ValueError, "one_observation"):
            cohort_splits([0, 1], ["person", "person"])

    def test_weights_normalize_and_missing_sources_withhold_or_fall_back(self):
        def pool(game, eeg, quality, **options):
            return fuse_probabilities(game, eeg, quality, behaviour_origin=BEHAVIOUR_ORIGIN,
                                      eeg_origin=EEG_ORIGIN, **options)

        state = pool(.7, .3, .25)
        self.assertAlmostEqual(state["probability"], .62)
        self.assertEqual(state["weights"], {"behaviour": .8, "eeg": .2})
        self.assertAlmostEqual(pool(.7, .3, .25, quality_guided=False)["probability"], .5)
        self.assertEqual(pool(.7, .3, 0)["probability"], .7)
        self.assertEqual(pool(None, .3, .25)["probability"], .3)
        self.assertEqual(pool(.7, None, None)["probability"], .7)
        self.assertEqual(pool(None, None, None)["reason"], "no_eligible_modalities")
        with self.assertRaises(ValueError):
            pool(.7, .3, None)
        with self.assertRaises(ValueError):
            pool(.7, .3, np.nan)

    def test_synthetic_eeg_and_astro_origins_withhold(self):
        for game_origin, eeg_origin in ((BEHAVIOUR_ORIGIN, "synthetic"), ("astro-rescue-0.3", EEG_ORIGIN)):
            with self.subTest(source=(game_origin, eeg_origin)):
                result = fuse_probabilities(.6, .7, .9, behaviour_origin=game_origin, eeg_origin=eeg_origin)
                self.assertEqual(result, {"probability": None, "weights": None,
                                          "reason": "unsupported_modality_origin"})

    def test_score_threshold_brier_and_uncertainty(self):
        labels = np.array([0, 1] * 10)
        scores = np.where(labels == 1, .75, .25)
        result = score_report(labels, scores, cohort_splits(labels, np.arange(len(labels))))
        self.assertEqual(result["pooled"]["balanced_accuracy"], 1)
        self.assertEqual(result["pooled"]["brier"], .0625)
        self.assertEqual(result["conditional_95"]["auroc"], [1, 1])
        self.assertEqual(result["pooled"]["confusion"], [[10, 0], [0, 10]])

    def test_real_prediction_stress_keeps_folds_and_counts(self):
        labels = np.array([0, 1] * 6)
        splits = cohort_splits(labels, np.arange(len(labels)))
        results = _stress_tests(labels, np.full(12, .7), np.full(12, .25), np.ones(12), splits)
        self.assertAlmostEqual(results["eeg_quality_capped_at_0_25"]["quality_guided"]["mean_eeg_weight"], .2)
        self.assertEqual(results["eeg_quality_capped_at_0_25"]["equal_weight"]["mean_eeg_weight"], .5)
        self.assertEqual(results["both_missing"]["quality_guided"]["withheld"], 12)
        self.assertEqual(results["eeg_missing"]["quality_guided"]["available"], 12)

    def test_core_and_hits_are_reported_on_their_respective_cohorts(self):
        rows = [Behaviour(f"demo-{i}", "1", i % 2, 8 + i / 3, (float(i),) * 12,
                          (float(i % 4),) * 4 if i < 12 else None) for i in range(20)]
        result = behaviour_report(rows)
        self.assertEqual(result["core"]["n"], 20)
        self.assertEqual(result["hits_subset"]["n"], 12)
        self.assertNotIn("hits_only_logistic", result["core"]["models"])
        self.assertIn("hits_only_logistic", result["hits_subset"]["models"])
        self.assertNotIn("demo-0", json.dumps(result, allow_nan=False))

    def test_read_verified_working_speed_and_exclude_undetermined(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ids = ("example-a", "example-b", "example-c")
            people = [{"user": key, "diagnosed": status, "age": 9}
                      for key, status in zip(ids, ("yes", "undetermined", "no"), strict=True)]
            (root / "users_demographics.json").write_text(json.dumps(people), encoding="utf-8")
            for index, key in enumerate(ids):
                path = root / key / CONDITION / "100" / f"{key}_GAME_DATA.csv"
                path.parent.mkdir(parents=True)
                summary = {f"{group}{block}": (4 if group == FIELDS[0] else 1)
                           for group in FIELDS[:3] for block in range(1, 5)}
                summary["maxBots"] = json.dumps([4] * 14)
                if index == 2:
                    summary[FIELDS[0] + "1"] = 9
                with path.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(summary))
                    writer.writeheader()
                    writer.writerow(summary)
            with redirect_stdout(StringIO()) as stdout:
                rows, audit = read_behaviour(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].values[:4], (4,) * 4)
            self.assertIsNone(rows[0].hits)
            self.assertEqual(audit["undetermined_assessment"], 1)
            self.assertEqual(audit["working_speed_integrity_mismatch"], 1)
            self.assertEqual(stdout.getvalue(), "")

    def test_pairing_requires_participant_condition_and_session(self):
        people = [Behaviour("example", "100", 1, 10, (1,) * 12, None)]
        def recording(person, session, condition):
            return SimpleNamespace(participant=SimpleNamespace(key=person), session_key=session, condition=condition)

        exact = recording("example", "100", CONDITION)
        other_records = [recording("another", "100", CONDITION), recording("example", "200", CONDITION),
                         recording("example", "100", "Cognifit")]
        dataset = SimpleNamespace(inventory=lambda: SimpleNamespace(recordings=[exact, *other_records]),
                                  metadata=lambda _: SimpleNamespace(device="EEG", rate_hz=128, scalp_channels=("A",)))
        with patch("balladeer_multimodal_data.BalladeerDataset", return_value=dataset):
            _, paired = pairing_inventory(Path("."), people)
        self.assertEqual(len(paired[("EEG", 128, ("A",))]), 1)
        self.assertIs(paired[("EEG", 128, ("A",))][0][0], exact)
