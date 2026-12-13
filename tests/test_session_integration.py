"""Unit checks for session timing, quality, and observation boundaries."""
from pathlib import Path
import sys
import unittest

import numpy as np

from qraftnet.session.observations import Session, camera_summary
from qraftnet.session.twin import RATE, observe_eeg, simulate

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from qraftnet_camera_worker import Observer


class SessionTests(unittest.TestCase):
    @staticmethod
    def event(kind, t):
        return {"kind": kind, "run": "synthetic_test", "clock_ms": t, "uncertainty_ms": 5}

    def test_common_windows_and_no_human_fusion_with_simulated_eeg(self):
        session = Session(1000)
        session.game_event(self.event("block_start", 2000), 2100)
        session.game_event(self.event("toggle", 3000), 3100)
        for t in range(2000, 10000, 100):
            session.camera_frame({"clock_ms": t, "valid": True, "away": t >= 7000,
                                  "blink": t == 2300, "yaw": 4, "pitch": 0})
        self.assertEqual(session.report(9999)["windows"], [])
        row = session.report(10001)["windows"][0]
        self.assertEqual((row["start_ms"], row["end_ms"], row["game_actions"]), (1000, 9000, 1))
        self.assertEqual(row["virtual_eeg"]["start_ms"], 1000)
        self.assertEqual(row["camera"]["coverage"], 1)
        self.assertEqual(row["camera"]["facing_fraction"], 0.625)
        self.assertEqual(row["camera"]["blink_events"], 1)
        self.assertEqual(row["analysis"]["observed_sources"], ["game", "webcam"])
        self.assertEqual(row["analysis"]["linked_game_and_pose"]["actions_with_pose_observation"], 1)
        self.assertIsNone(row["analysis"]["attention_score"])
        session.game_event(self.event("interruption", 10500), 10600)
        session.game_event(self.event("score", 10501) | {
            "score": {"status": "interrupted", "hits": 1, "commissions": 0, "omissions": None}
        }, 10600)
        session.finish(10800)
        self.assertEqual(session.report(11000), session.report(20000))
        self.assertIsNone(session.report(11000)["combined_attention"])

    def test_clock_rejection_and_no_tracking_unknown(self):
        session = Session(1000)
        with self.assertRaisesRegex(ValueError, "clock_uncertain"):
            session.game_event(self.event("block_start", 2000) | {"uncertainty_ms": 250}, 2020)
        with self.assertRaisesRegex(ValueError, "event_outside_session"):
            session.game_event(self.event("block_start", 2000), 1500)
        self.assertEqual(camera_summary([], 0, 8000)["quality"], "insufficient_tracking")
        self.assertIsNone(camera_summary([], 0, 8000)["facing_fraction"])

    def test_virtual_stages_faults_and_timestamps(self):
        normal = observe_eeg(1200)
        self.assertGreater(normal["usable_fraction"], 0.5)
        self.assertIsNotNone(normal["alpha_relative_power"])
        self.assertEqual(normal, observe_eeg(1200))
        stream, lost = simulate(1200, faults=True, fault_index=1)
        self.assertLess(len(stream), 8 * RATE)
        self.assertGreater(lost["packet_loss_fraction"], 0)
        self.assertEqual(stream[0].timestamp_s, 1.2)
        self.assertGreater(np.diff([sample.timestamp_s for sample in stream]).max(), 1 / RATE)
        self.assertGreater(observe_eeg(1200, faults=True, fault_index=2)["saturated_cell_fraction"], 0)
        self.assertGreater(observe_eeg(1200, faults=True, fault_index=3)["detached_channel_cell_fraction"], 0)

    def test_camera_calibration_short_blink_and_sustained_turn(self):
        observer = Observer()
        for i in range(20):
            self.assertFalse(observer.observation(i * 100, 0, 0, 0)["valid"])
        self.assertTrue(observer.observation(2100, 0, 0, 0)["valid"])
        self.assertFalse(observer.observation(2200, 24, 0, 0.9)["away"])
        self.assertTrue(observer.observation(2320, 24, 0, 0)["blink"])
        for t in range(2400, 3700, 100):
            self.assertFalse(observer.observation(t, 24, 0, 0)["away"])
        self.assertTrue(observer.observation(3700, 24, 0, 0)["away"])
        self.assertFalse(observer.observation(3900)["valid"])
        self.assertFalse(observer.observation(4000, 24, 0, 0)["away"])
        self.assertFalse(observer.observation(5700, 24, 0, 0)["away"])


if __name__ == "__main__":
    unittest.main()
