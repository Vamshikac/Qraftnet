"""Synthetic coverage for the research-only EEG inference boundary."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

import numpy as np

from qraftnet.contracts.eeg import Device, EEGMetadata, EEGSample
from qraftnet.eeg.features import FEATURES, RecordingFeatures
from qraftnet.eeg.inference import (
    CONDITION, SETTINGS, RecordingInput, ResearchEEGInference, SignalQuality,
    fit_research_models, load_research_bundle, save_research_bundle, summarize_completed_recording,
)
from qraftnet.ingestion.balladeer import EPOC_CHANNELS


class ResearchInferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        width = len(EPOC_CHANNELS) * len(FEATURES)
        matrix = np.arange(12 * width, dtype=float).reshape(12, width)
        cls.models = fit_research_models(matrix, [0] * 6 + [1] * 6, np.arange(8, 20))
        cls.inference = ResearchEEGInference(cls.models)

    def setUp(self):
        self.metadata = EEGMetadata(Device.EPOC_X, 128, EPOC_CHANNELS, (), 14, None, "emotiv_export_epoch")
        shape = (len(EPOC_CHANNELS), len(FEATURES))
        self.recording = RecordingInput(
            self.metadata, CONDITION, "balladeer_release", SETTINGS, SignalQuality(1100, 1024, 3),
            RecordingFeatures(np.ones(shape), np.full(shape, 3)),
        )

    def test_round_trip_all_three_models(self):
        expected = self.inference.predict(self.recording, age_years=12)
        self.assertIsNotNone(expected.eeg_probability)
        self.assertIsNotNone(expected.age_probability)
        self.assertEqual(expected.prevalence_probability, 0.5)
        self.assertIsNone(expected.uncertainty_interval)
        with tempfile.TemporaryDirectory() as tmp:
            path = save_research_bundle(self.models, Path(tmp), class_counts=(6, 6))
            with self.assertRaisesRegex(ValueError, "trusted_local"):
                load_research_bundle(path)
            actual = load_research_bundle(path, trusted_local=True).predict(self.recording, age_years=12)
            self.assertEqual(expected, actual)

    def test_artifact_integrity_and_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            path = save_research_bundle(self.models, directory, class_counts=(6, 6))
            with ZipFile(path) as bundle:
                manifest = json.loads(bundle.read("manifest.json"))
                data = bundle.read("models.joblib")
            for reason, metadata, contents in (
                ("checksum", manifest, data + b"corrupt"),
                ("environment", {**manifest, "contract": {}}, data),
            ):
                with self.subTest(reason=reason):
                    with ZipFile(path, "w") as bundle:
                        bundle.writestr("manifest.json", json.dumps(metadata))
                        bundle.writestr("models.joblib", contents)
                    with self.assertRaisesRegex(ValueError, reason):
                        load_research_bundle(path, trusted_local=True)
            with self.assertRaisesRegex(ValueError, "unreadable"):
                load_research_bundle(directory / "missing", trusted_local=True)
            (directory / ".git").mkdir()
            with self.assertRaisesRegex(ValueError, "outside_git"):
                save_research_bundle(self.models, directory, class_counts=(6, 6))

    def test_incompatible_source_or_schema_abstains(self):
        for changed in (
            replace(self.recording, feature_names=FEATURES[::-1]),
            replace(self.recording, metadata=replace(self.metadata, scalp_channels=EPOC_CHANNELS[::-1])),
            replace(self.recording, metadata=replace(self.metadata, rate_hz=256)),
            replace(self.recording, metadata=replace(self.metadata, device=Device.EPOC_PLUS)),
            replace(self.recording, metadata=replace(self.metadata, units="V")),
            replace(self.recording, condition="different_task"),
            replace(self.recording, settings=replace(SETTINGS, high_hz=30)),
            replace(self.recording, origin="physical"),
            replace(self.recording, origin="synthetic"),
            replace(self.recording, level="window"),
        ):
            with self.subTest(changed=changed):
                result = self.inference.predict(changed)
                self.assertIsNone(result.eeg_probability)
                self.assertTrue(result.withheld_reasons)

    def test_insufficient_signal_and_missing_age_are_independent(self):
        for quality in (SignalQuality(0, 0, 0), SignalQuality(1400, 1024, 3),
                        SignalQuality(1100, 1024, 2), SignalQuality(1100, 1024, 30)):
            result = self.inference.predict(replace(self.recording, quality=quality), age_years=12)
            self.assertIsNone(result.eeg_probability)
            self.assertIsNotNone(result.age_probability)
            self.assertEqual(result.quality, quality)
        no_age = self.inference.predict(self.recording, age_years=float("nan"))
        self.assertIsNotNone(no_age.eeg_probability)
        self.assertIsNone(no_age.age_probability)
        summary = self.recording.summary
        values = summary.median.copy()
        values[0, 0] = np.nan
        for candidate, reason in (
            (replace(summary, median=values), "missing_or_nonfinite_features"),
            (replace(summary, valid_window_counts=summary.valid_window_counts - 1), "invalid_feature_window_support"),
            (replace(summary, median=summary.median.ravel()), "invalid_feature_dimensions_or_type"),
        ):
            result = self.inference.predict(replace(self.recording, summary=candidate))
            self.assertIsNone(result.eeg_probability)
            self.assertIn(reason, result.withheld_reasons)

    def test_complete_recording_path_and_single_window_abstention(self):
        def samples(seconds):
            for index in range(seconds * 128):
                t = index / 128
                yield EEGSample(t, index % 128, tuple(
                    20 * np.sin(2 * np.pi * 10 * t + i / 4) + 5 * np.sin(2 * np.pi * 18 * t)
                    for i in range(len(EPOC_CHANNELS))
                ))

        for seconds, eligible in ((4, False), (48, True)):
            request = summarize_completed_recording(samples(seconds), self.metadata, condition=CONDITION,
                                                    origin="balladeer_lossless_replay")
            self.assertEqual(self.inference.predict(request).eeg_probability is not None, eligible)

    def test_fit_rejects_single_class(self):
        with self.assertRaisesRegex(ValueError, "invalid_training_cohort"):
            fit_research_models(np.ones((4, 238)), [1] * 4, [12] * 4)
