"""Virtual EEG contract and hardware fault regression tests."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

import numpy as np

from qraftnet.session.virtual_eeg import Hardware, VirtualEEG, synthetic_source

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from demo_virtual_eeg import describe


class VirtualEEGTests(unittest.TestCase):
    def setUp(self):
        samples, self.metadata = synthetic_source(16)
        self.samples = tuple(samples)

    def stream(self, hardware=None, **kwargs):
        return VirtualEEG(self.samples, self.metadata, origin="recorded_balladeer", hardware=hardware, **kwargs)

    def test_lossless_pacing_and_reconnect_preserve_source_samples(self):
        t = [5.0]

        def wait(delay):
            t[0] += delay

        twin = self.stream(clock=lambda: t[0], wait=wait)
        twin.connect()
        packets = twin.start()
        first = next(packets)
        self.assertAlmostEqual(first.emitted_s, 5 + self.samples[31].timestamp_s)
        twin.reconnect()
        replay = list(twin.start(paced=False))
        self.assertEqual(list(packets), [])
        self.assertEqual(tuple(sample for packet in replay for sample in packet.samples), self.samples)
        self.assertEqual(twin.status()["epoch"], 2)
        self.assertEqual(twin.status()["origin"], "balladeer_lossless_replay")
        self.assertEqual(twin.metadata, self.metadata)

    def test_hardware_effects_and_transport_failures_are_distinct(self):
        config = Hardware(noise_uv=1, dropout=(0, 10, 10), flat=(1, 20, 10), artifact=(2, 40, 20),
                          lost_packets=(3,), gap=(50, 0.25), disconnect_packet=8)
        twin = self.stream(config)
        twin.connect()
        packets = list(twin.start(paced=False))
        self.assertNotIn(3, [p.sequence for p in packets])
        self.assertEqual(twin.state, "failed")
        self.assertEqual(twin.status()["transport_dropped_samples"], 32)
        self.assertEqual(twin.status()["detached_cells"], 10)
        self.assertEqual(twin.status()["clipped_cells"], 20)
        self.assertTrue(np.isnan(twin.samples[10].scalp_uv[0]))
        self.assertAlmostEqual(twin.samples[50].timestamp_s - twin.samples[49].timestamp_s, 0.25 + 1/128)
        self.assertEqual(twin.samples[50].original_timestamp_s, self.samples[50].timestamp_s)
        other = self.stream(config)
        np.testing.assert_equal([s.scalp_uv for s in twin.samples], [s.scalp_uv for s in other.samples])
        self.assertEqual(describe(self.stream(config))["inference"], "withheld_incompatible_acquisition")

    def test_rate_conversion_is_explicit_and_rejects_source_discontinuities(self):
        twin = self.stream(Hardware(), rate_hz=256)
        self.assertEqual(twin.status()["source_rate_hz"], 128)
        self.assertEqual(twin.status()["sample_rate_hz"], 256)
        self.assertEqual(len(twin.samples), len(self.samples) * 2)
        self.assertIsNone(twin.samples[0].original_timestamp_s)
        self.assertEqual(twin.metadata.time_origin, "virtual_sample_clock")
        edited = (self.samples[0], replace(self.samples[1], counter=8), *self.samples[2:])
        with self.assertRaisesRegex(ValueError, "counter"):
            VirtualEEG(edited, self.metadata, origin="recorded_balladeer", hardware=Hardware(), rate_hz=256)

    def test_synthetic_qc_never_requests_research_model(self):
        samples, metadata = synthetic_source(16, 500)
        twin = VirtualEEG(samples, metadata, origin="synthetic_test", hardware=Hardware(noise_uv=1))
        result = describe(twin)
        self.assertEqual(result["acquisition"]["origin"], "synthetic_digital_twin")
        self.assertEqual(result["inference"], "withheld_incompatible_acquisition")
        self.assertEqual(result["features"]["finite_cells"], 68)


if __name__ == "__main__":
    unittest.main()
