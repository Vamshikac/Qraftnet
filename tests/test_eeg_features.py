import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from qraftnet.eeg.features import FEATURES, aggregate_recording, extract_window
from qraftnet.eeg.preprocessing import WindowQuality
from qraftnet.ingestion.balladeer import CGX_CHANNELS


class EEGFeatureTests(unittest.TestCase):
    def features(self, signals, rate=128, usable=True, reasons=None):
        data = np.asarray(signals).T
        channels = tuple(f"C{i}" for i in range(data.shape[1]))
        window = WindowQuality(0, len(data), channels, reasons or ((),) * len(channels),
                               (), (), (), 1.0, usable, data)
        return extract_window(window, rate)

    def test_band_power_and_ratio_across_native_rates(self):
        for rate in (128, 256, 500):
            with self.subTest(rate=rate):
                t = np.arange(4 * rate) / rate
                signal = 2 * np.sin(2 * np.pi * 6 * t) + np.sin(2 * np.pi * 20 * t)
                row = dict(zip(FEATURES, self.features([signal], rate)[0]))
                self.assertAlmostEqual(row["theta_power_uv2"], 2.0, places=8)
                self.assertAlmostEqual(row["beta_power_uv2"], 0.5, places=8)
                self.assertAlmostEqual(row["theta_relative_power"], 0.8, places=8)
                self.assertAlmostEqual(row["theta_beta_ratio"], 4.0, places=8)

    def test_hjorth_and_time_domain(self):
        t = np.arange(512) / 128
        sine = np.sin(2 * np.pi * 10 * t)
        row = dict(zip(FEATURES, self.features([sine])[0]))
        self.assertAlmostEqual(row["hjorth_activity_uv2"], 0.5, places=8)
        self.assertAlmostEqual(row["hjorth_mobility_per_s"], 256 * np.sin(np.pi * 10 / 128), delta=0.1)
        self.assertAlmostEqual(row["hjorth_complexity"], 1, delta=0.01)
        self.assertAlmostEqual(row["mad_uv"], np.median(np.abs(sine - np.median(sine))))
        self.assertAlmostEqual(row["line_length_uv_per_s"], np.mean(np.abs(np.diff(sine))) * 128)

    def test_entropy_and_undefined_ratio(self):
        t = np.arange(512) / 128
        sine = np.sin(2 * np.pi * 6 * t)
        noise = np.random.default_rng(19).normal(size=t.size)
        results = self.features([sine, noise])
        entropy, ratio = FEATURES.index("spectral_entropy"), FEATURES.index("theta_beta_ratio")
        self.assertTrue(0 <= results[0, entropy] < results[1, entropy] <= 1)
        self.assertTrue(np.isnan(results[0, ratio]))

    def test_rejected_flat_invalid_and_short_inputs(self):
        sine = np.sin(2 * np.pi * 8 * np.arange(512) / 128)
        with_gap = sine.copy()
        with_gap[20] = np.nan
        x = self.features([sine, sine, np.zeros(512), with_gap],
                          reasons=((), ("flat_channel",), (), ()))
        self.assertTrue(np.isfinite(x[0]).any())
        self.assertTrue(np.isnan(x[1:]).all())
        self.assertTrue(np.isnan(self.features([sine], usable=False)).all())
        self.assertTrue(np.isnan(self.features([sine[:200]])).all())

    def test_recording_median_requires_support_per_cell(self):
        windows = np.array([[[1., 9.]], [[3., np.nan]], [[10., np.inf]]])
        result = aggregate_recording(windows)
        np.testing.assert_array_equal(result.valid_window_counts, [[3, 1]])
        np.testing.assert_array_equal(result.median, [[3., np.nan]])
        self.assertTrue(np.isnan(aggregate_recording(np.empty((0, 1, 2))).median).all())

    def test_cli_exports_grouping_and_qc_only_to_private_location(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "extract_balladeer_eeg_features.py"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "source"
            session = root / "synthetic" / "SlacklineLvl1" / "1700000000"
            session.mkdir(parents=True)
            (root / "users_demographics.json").write_text(json.dumps(
                [{"user": "synthetic", "group": 2, "diagnosed": "undetermined"}]), encoding="utf-8")
            with (session / "synthetic_EEG_CGX_test.csv").open("w", newline="", encoding="utf-8") as handle:
                rows = csv.writer(handle)
                rows.writerow(["timestamps", "Packet Counter", *(f"{c}(uV)" for c in CGX_CHANNELS)])
                for i in range(6000):
                    rows.writerow([i / 500, i % 128, *([np.sin(2 * np.pi * 10 * i / 500)] * 29)])
            blocked = subprocess.run([sys.executable, "-B", str(script), str(root),
                                      "--output-dir", str(root)], capture_output=True, text=True)
            self.assertEqual(blocked.returncode, 2)
            self.assertIn("output_must_be_outside_repository_and_dataset", blocked.stdout)
            private = Path(temporary) / "private"
            good = subprocess.run([sys.executable, "-B", str(script), str(root),
                                   "--output-dir", str(private)], capture_output=True, text=True, check=True)
            self.assertNotIn("synthetic", good.stdout)
            self.assertNotIn("1700000000", good.stdout)
            self.assertEqual(json.loads(good.stdout)["unique_window_participants"], 1)
            archives = list(private.rglob("*.npz"))
            self.assertEqual(len(archives), 1)
            with np.load(archives[0], allow_pickle=False) as result:
                metadata = json.loads(str(result["metadata"]))
                quality = json.loads(str(result["window_qc"]))
                self.assertEqual(metadata["participant"], "synthetic")
                self.assertEqual(metadata["session"], "1700000000")
                self.assertNotIn("diagnosed", metadata)
                self.assertEqual(result["windows"].shape, (3, 29, len(FEATURES)))
                self.assertEqual(len(quality), 3)
            subprocess.run([sys.executable, "-B", str(script), str(root),
                            "--output-dir", str(private), "--recording-only"],
                           capture_output=True, text=True, check=True)
            new_archive, = set(private.rglob("*.npz")) - set(archives)
            with np.load(new_archive, allow_pickle=False) as result:
                self.assertNotIn("windows", result.files)
                self.assertNotIn("window_qc", result.files)
                self.assertEqual(result["recording_median"].shape, (29, len(FEATURES)))
                self.assertIn("recording_qc", result.files)
