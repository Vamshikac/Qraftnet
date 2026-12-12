"""Replay contract tests with a synthetic CSV in the BALLADEER loader format."""

from contextlib import closing
import csv
from http.client import HTTPConnection
import json
import math
from pathlib import Path
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest

import numpy as np

from qraftnet.acquisition.monitor import Monitor
from qraftnet.acquisition.replay import ReplayCatalog
from qraftnet.acquisition.virtual import Simulation, State, StateError
from qraftnet.eeg.features import aggregate_recording, extract_window
from qraftnet.eeg.preprocessing import Coverage, Settings, assess
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError, EPOC_CHANNELS
from scripts.run_virtual_eeg import VirtualEEGServer


class ReplayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = 0
        (self.root / "users_demographics.json").write_text(
            json.dumps([{"user": "fixture-person", "group": 2, "diagnosed": "no"}]), encoding="utf-8")
        self.path = self.root / "fixture-person" / "AttentionRobotsDesktop" / "1700000000" / "fixture-person_EEG_EPOCX_fixture.csv"
        self.path.parent.mkdir(parents=True)
        self.write_archive()
        self.dataset = BalladeerDataset(self.root)
        self.recording = self.dataset.inventory().recordings[0]
        game = SimpleNamespace(participant="fixture-person", session="1700000000", values=(1,) * 12, hits=None)
        self.catalog = ReplayCatalog(self.dataset, [game])
        self.token = self.catalog.choices()[0]["id"]

    def write_archive(self, *, backwards=False):
        with self.path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["headset type:EPOCX", "sampling rate:128", "samples:2560", "channels:16",
                             "start timestamp:1000", f"stop timestamp:{1002 + 2559 / 128}"])
            writer.writerow(["Timestamp", "OriginalTimestamp", "EEG.Counter", *(f"EEG.{c}" for c in EPOC_CHANNELS)])
            for index in range(2560):
                gap = 2 if index >= 1024 else 0
                timestamp = 1000 + index / 128 + gap
                if backwards and index == 12:
                    timestamp -= 1
                writer.writerow([timestamp, timestamp + 100, (index + (8 if gap else 0)) % 128,
                                 *(4000 + 30 * math.sin(2 * math.pi * 10 * index / 128 + channel)
                                   for channel in range(14))])

    def test_paces_native_packets_and_preserves_gap_and_clocks(self):
        replay = self.catalog.open(self.token, lambda: self.now)
        replay.connect()
        replay.start()
        source = tuple(self.dataset.samples(self.recording))
        self.assertEqual(replay.read()[0].sample, source[0])
        self.now = 1
        self.assertEqual(len(replay.read()), 128)
        self.now = 8
        self.assertEqual(replay.read()[-1].sample, source[1023])
        self.now = 9.9
        self.assertFalse(replay.read())
        self.now = 10
        arrived = replay.read()[0]
        self.assertEqual(arrived.sample, source[1024])
        self.assertEqual(arrived.elapsed_s, 10)
        self.assertEqual(arrived.sample.original_timestamp_s, 1110)
        self.assertEqual(arrived.sample.counter, 8)
        self.assertEqual(replay.metadata.scalp_channels, EPOC_CHANNELS)

    def test_full_replay_agrees_exactly_with_phase_four_features(self):
        monitor = Monitor(clock=lambda: self.now)
        monitor.connect()
        monitor.start_replay(self.catalog, self.token)
        self.now = 22
        state = monitor.snapshot()
        coverage = Coverage()
        meta = self.dataset.metadata(self.recording)
        windows = [extract_window(window, meta.rate_hz) for window in assess(
            self.dataset.samples(self.recording), meta, Settings.for_device(meta), coverage) if window.usable]
        expected = aggregate_recording(np.stack(windows))
        actual = state["features"]["recording_summary"]
        np.testing.assert_array_equal(np.asarray(actual["median"], dtype=float), expected.median)
        np.testing.assert_array_equal(actual["valid_window_counts"], expected.valid_window_counts)
        self.assertEqual(state["quality"]["valid_windows"], coverage.usable_windows)
        self.assertGreater(state["quality"]["stream_reasons"]["timestamp_gap"], 0)
        self.assertEqual(state["session"]["status"], "completed")
        self.assertEqual(state["session"]["delivered_samples"], 2560)
        self.assertIsNone(state["session"]["missing_samples"])
        self.assertFalse(state["availability"]["live_signal"])
        self.assertFalse(state["availability"]["prediction"])

    def test_scoped_stop_and_synthetic_switch_do_not_reuse_archive_data(self):
        monitor = Monitor(clock=lambda: self.now)
        monitor.connect()
        monitor.start_replay(self.catalog, self.token)
        start = monitor.snapshot()
        with self.assertRaises(StateError):
            monitor.start(Simulation())
        self.now = 7
        monitor.stop(start["session"]["id"])
        stopped = monitor.snapshot()
        self.now = 20
        self.assertEqual(monitor.snapshot()["session"], stopped["session"])
        monitor.start(Simulation())
        current = monitor.snapshot()
        self.assertEqual(current["source"]["kind"], "synthetic")
        self.assertIsNone(current["historical_game"])
        self.assertNotEqual(current["session"]["id"], stopped["session"]["id"])
        self.assertEqual(current["latest_samples"][0]["timestamp_s"], 0)

    def test_catalog_and_historical_game_hide_identifiers_and_require_exact_match(self):
        choices = json.dumps(self.catalog.choices())
        self.assertNotIn("fixture-person", choices)
        self.assertNotIn("1700000000", choices)
        replay = self.catalog.open(self.token)
        self.assertEqual(replay.historical_game["pairing"], "verified_participant_task_session_folder")
        different = SimpleNamespace(participant="fixture-person", session="1700000001", values=(1,) * 12, hits=None)
        catalog = ReplayCatalog(self.dataset, [different])
        self.assertFalse(catalog.choices()[0]["same_session_game_available"])
        self.assertIsNone(catalog.open(catalog.choices()[0]["id"]).historical_game)

    def test_bad_archive_rejected_without_rewriting_or_leaving_source_active(self):
        self.write_archive(backwards=True)
        before = self.path.read_bytes()
        monitor = Monitor(clock=lambda: self.now)
        monitor.connect()
        with self.assertRaisesRegex(DatasetError, "archived_timestamp_order_invalid"):
            monitor.start_replay(self.catalog, self.token)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(monitor.snapshot()["connection"], State.CONNECTED)
        self.assertEqual(monitor.snapshot()["source"]["kind"], "synthetic")

    def test_local_api_uses_opaque_recording_token_and_refuses_live_id(self):
        with VirtualEEGServer(0, Monitor(clock=lambda: self.now), replay_catalog=self.catalog) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
            thread.start()
            try:
                with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=3)) as client:
                    def request(action, body=None):
                        client.request("GET" if body is None else "POST", "/api/eeg/v1/" + action,
                                       None if body is None else json.dumps(body),
                                       {"Content-Type": "application/json"})
                        response = client.getresponse()
                        return response.status, json.loads(response.read())

                    self.assertFalse(request("replay-catalog")[1]["physical_available"])
                    self.assertEqual(request("connect", {})[0], 200)
                    self.assertEqual(request("replay", {"recording_id": self.token, "session_id": "live"})[0], 400)
                    code, state = request("replay", {"recording_id": self.token})
                    self.assertEqual(code, 200)
                    self.assertEqual(state["source"]["kind"], "balladeer_lossless_replay")
                    self.assertEqual(state["latest_samples"][0]["timestamp_s"], 1000)
                    self.assertNotIn("fixture-person", json.dumps(state))
                    self.assertEqual(request("stop", {"session_id": state["session"]["id"]})[0], 200)
            finally:
                server.shutdown()
                thread.join()
