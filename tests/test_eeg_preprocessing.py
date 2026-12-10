"""Synthetic offline EEG filter and quality tests."""
from dataclasses import replace
import math
import unittest

import numpy as np

from qraftnet.contracts.eeg import Device, EEGMetadata, EEGSample
from qraftnet.eeg.preprocessing import Coverage, Settings, assess


class PreprocessingTests(unittest.TestCase):
    def setUp(self):
        self.metadata = EEGMetadata(Device.EPOC_X, 128, ("A", "B", "C", "D", "E"),
                                    (), 7, None, "test")
        self.settings = replace(Settings.for_device(self.metadata), edge_s=0, overlap=0)
        self.t = np.arange(128 * 12) / 128
        self.signal = 20 * np.sin(2 * np.pi * 10 * self.t)
        self.values = np.repeat(self.signal[:, None], 5, axis=1)

    def run_signal(self, values=None, timestamps=None, settings=None, counters=None):
        values = self.values if values is None else values
        timestamps = self.t if timestamps is None else timestamps
        counters = np.arange(len(values)) % 128 if counters is None else counters
        coverage = Coverage()
        samples = (EEGSample(float(t), int(c), tuple(row))
                   for t, c, row in zip(timestamps, counters, values))
        windows = list(assess(samples, self.metadata, settings or self.settings, coverage))
        return windows, coverage

    def test_frequency_response_preserves_middle_band(self):
        mixed = self.signal + 20 * np.sin(2 * np.pi * 55 * self.t)
        windows, _ = self.run_signal(np.repeat(mixed[:, None], 5, axis=1))
        middle = windows[1].filtered_uv[:, 0]
        expected = self.signal[512:1024]
        self.assertLess(np.sqrt(np.mean((middle - expected) ** 2)), 0.5)

    def test_timestamp_gap_is_a_filter_boundary(self):
        times = self.t.copy()
        times[768:] += 1
        changed = self.values.copy()
        changed[768:] += 5000
        first, coverage = self.run_signal(self.values, times)
        second, _ = self.run_signal(changed, times)
        self.assertEqual([(w.start, w.stop) for w in first], [(0, 512), (768, 1280)])
        self.assertEqual(coverage.reasons["timestamp_gap"], 1)
        np.testing.assert_array_equal(first[0].filtered_uv, second[0].filtered_uv)

    def test_counter_gap_and_missing_values_are_local(self):
        values = self.values.copy()
        values[50, 0] = np.nan
        counters = np.arange(len(values)) % 128
        counters[1024:] = (counters[1024:] + 2) % 128
        windows, coverage = self.run_signal(values, counters=counters)
        self.assertEqual(coverage.reasons["candidate_missing_counter_samples"], 2)
        self.assertEqual(windows[0].reasons[0], ("missing_samples",))
        self.assertLess(windows[0].finite_fraction[0], 1)
        self.assertTrue(np.isnan(windows[0].filtered_uv[:, 0]).all())
        self.assertTrue(windows[0].usable)
        self.assertTrue(windows[-1].usable)

    def test_flat_and_amplitude_artifacts_only_reject_affected_window(self):
        values = self.values.copy()
        values[:512, 0] = 1
        values[100, 1] = 1500
        windows, coverage = self.run_signal(values)
        self.assertIn("flat_channel", windows[0].reasons[0])
        self.assertIn("amplitude_excursion", windows[0].reasons[1])
        self.assertIn("amplitude_step", windows[0].reasons[1])
        self.assertFalse(windows[0].usable)
        self.assertEqual(coverage.usable_windows, 2)
        self.assertEqual(coverage.usable_samples, 1024)

    def test_invalid_row_breaks_timing_without_losing_later_windows(self):
        samples = [
            EEGSample(float(t), i % 128, tuple(row))
            for i, (t, row) in enumerate(zip(self.t, self.values))
        ]
        samples[600] = None
        samples[100] = replace(samples[100], scalp_uv=(math.nan, *samples[100].scalp_uv[1:]))
        coverage = Coverage()
        windows = list(assess(samples, self.metadata, self.settings, coverage))
        self.assertEqual(coverage.reasons["invalid_sample_row"], 1)
        self.assertEqual(windows[0].reasons[0], ("missing_samples",))
        self.assertEqual(windows[1].start, 601)
        self.assertTrue(windows[1].usable)

    def test_overlap_coverage_counts_each_sample_once(self):
        windows, coverage = self.run_signal(settings=replace(self.settings, overlap=0.5))
        self.assertEqual(len(windows), 5)
        self.assertEqual(coverage.usable_samples, len(self.values))

    def test_filter_edges_are_reported(self):
        windows, coverage = self.run_signal(settings=replace(self.settings, edge_s=1))
        self.assertEqual([w.usable for w in windows], [False, True, False])
        self.assertEqual(coverage.rejected_window_reasons["filter_edge_or_short_run"], 2)

    def test_short_input_and_invalid_configuration(self):
        windows, coverage = self.run_signal(values=self.values[:50])
        self.assertEqual(windows, [])
        self.assertEqual(coverage.reasons["short_span_samples"], 50)
        with self.assertRaisesRegex(ValueError, "invalid_filter_band"):
            self.run_signal(settings=replace(self.settings, high_hz=64))

    def test_cgx_burst_clock_and_wrapping_do_not_split(self):
        metadata = replace(self.metadata, device=Device.CGX_QUICK_32R, rate_hz=500)
        config = replace(Settings.for_device(metadata), edge_s=0, window_s=1)
        timestamps = np.repeat(np.arange(50) * 0.02, 10) + np.tile(np.arange(10) * 0.0002, 50)
        samples = (EEGSample(float(t), i % 128, (float(np.sin(i)),) * 5)
                   for i, t in enumerate(timestamps))
        coverage = Coverage()
        self.assertEqual(len(list(assess(samples, metadata, config, coverage))), 1)
        self.assertEqual(coverage.reasons["timestamp_gap"], 0)
