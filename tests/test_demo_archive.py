"""Demo archive contract, privacy projection, durability and HTTP tests."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from contextlib import closing
from http.client import HTTPConnection
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from uuid import uuid4

from qraftnet.api.demo_contract import COUNTS, project
from qraftnet.api.demo_http import server_for
from qraftnet.api.demo_store import DemoConflict, DemoStore
from qraftnet.eeg.features import FEATURES

TOKEN = "fixture" * 8


def fixture(identity):
    counts = dict.fromkeys(COUNTS, 0)
    counts.update(planned_rounds=12, not_started_rounds=12, planned_ms=240000, metrics=None)
    return {
        "schema": "qraftnet-demo-session-v1", "purpose": "local_integration_demo", "session_id": identity,
        "status": "incomplete", "prediction": {"available": False},
        "timing": {"status": "unavailable", "game_clock": {"domain": "browser-performance", "unit": "ms", "originMs": 100},
                   "game_anchors": [{"eventSeq": 1, "eventType": "session_start", "tMs": 5, "browserMs": 105}]},
        "modalities": {
            "behaviour": {"source": "astro_rescue", "features": {
                "session_id": identity, "feature_schema": "astro-rescue-behavior-1", "purpose": "synthetic_demo",
                "protocol": "astro-rescue-0.3", "session": counts | {"status": "incomplete"},
            }},
            "webcam": {"availability": "available", "metrics": [{"name": "sampled_frames", "value": 10, "unit": "frames"}]},
            "eeg": {"source": "synthetic", "state": {
                "source": {"kind": "synthetic", "channel_names": ["SIM-1"], "rate_hz": 128, "units": "uV"},
                "session": {"id": identity, "status": "stopped", "playback_elapsed_s": 16.0,
                            "scheduled_samples": 2048, "delivered_samples": 2048, "missing_samples": 0},
                "quality": {"analyzed_samples": 2048, "usable_samples": 1800, "usable_fraction": 1800 / 2048,
                            "valid_windows": 5, "rejected_windows": 2},
                "features": {"names": list(FEATURES), "channels": ["SIM-1"],
                             "recording_summary": {"median": [[1.0] * len(FEATURES)],
                                                   "valid_window_counts": [[5] * len(FEATURES)]}},
                "latest_samples": [{"values_uv": [123]}],
            }},
        },
    }


class ArchiveTests(unittest.TestCase):
    def test_projection_drops_identifying_and_raw_fields(self):
        identity = str(uuid4())
        value = fixture(identity)
        value["participant"] = "fixture-private-marker"
        value["modalities"]["behaviour"]["features"]["events"] = ["fixture-private-marker"]
        value["modalities"]["webcam"]["frame"] = "fixture-private-marker"
        report = project(value, identity)
        self.assertNotIn("fixture-private-marker", json.dumps(report))
        self.assertNotIn("latest_samples", json.dumps(report))
        self.assertNotIn("sampled_frames", json.dumps(report))
        self.assertEqual(report["timing"]["anchors"][0]["browser_ms"], 105)
        self.assertEqual(report["modalities"]["eeg"]["state"]["quality"]["usable_samples"], 1800)
        self.assertIsNotNone(report["modalities"]["eeg"]["state"]["features"])
        self.assertFalse(report["fusion"]["available"])

    def test_reject_wrong_source_session_predictions_and_clock(self):
        identity = str(uuid4())
        for change in (
            lambda d: d["modalities"]["eeg"]["state"]["source"].update(kind="balladeer_lossless_replay"),
            lambda d: d["modalities"]["eeg"]["state"]["source"].update(kind="physical"),
            lambda d: d["modalities"]["eeg"]["state"]["session"].update(id=str(uuid4())),
            lambda d: d["prediction"].update(available=True),
            lambda d: d["modalities"]["eeg"]["state"].update(features=[]),
            lambda d: d["timing"]["game_anchors"][0].update(browserMs=107),
            lambda d: d["modalities"]["behaviour"]["features"].update(purpose="real_capture"),
        ):
            with self.subTest(change=change):
                value = fixture(identity)
                change(value)
                with self.assertRaises(ValueError):
                    project(value, identity)

    def test_mapped_clock_and_provisional_eeg(self):
        identity = str(uuid4())
        value = fixture(identity)
        timing = value["timing"]
        timing.update(status="estimated_software_clock_mapping", clock_id=str(uuid4()), probe_count=1,
                      browser_to_simulator_offset_s=-0.1, round_trip_ms=2, half_round_trip_ms=1,
                      acquisition_started_s=0, acquisition_scheduled_end_s=16)
        timing["game_anchors"][0]["estimated_acquisition_s"] = 0.005
        value["modalities"]["eeg"]["state"]["session"]["status"] = "running"
        result = project(value, identity)
        self.assertEqual(result["timing"]["software_mapping"]["clock_id"], timing["clock_id"])
        self.assertAlmostEqual(result["timing"]["anchors"][0]["estimated_acquisition_s"], 0.005)
        eeg = result["modalities"]["eeg"]["state"]
        self.assertTrue(eeg["quality"]["provisional"])
        self.assertIsNone(eeg["features"])

    def test_store_is_atomic_durable_and_idempotent(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.sqlite3"
            store = DemoStore(path)
            identity = str(uuid4())
            body = project(fixture(identity), identity)
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sorted(pool.map(store.save, [body] * 4)), [False, False, False, True])
            changed = deepcopy(body)
            changed["timing"]["origin_ms"] += 1
            with self.assertRaises(DemoConflict):
                store.save(changed)
            self.assertEqual(DemoStore(path).get(identity), json.loads(json.dumps(body)))
            self.assertIsNone(store.get(str(uuid4())))
            with closing(sqlite3.connect(path)) as connection, connection:
                connection.execute("PRAGMA user_version=99")
            with self.assertRaisesRegex(ValueError, "incompatible"):
                DemoStore(path)

    def test_http_archive_errors_and_fetch_after_reopen(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.sqlite3"
            identity = str(uuid4())
            endpoint = f"/api/demo/v1/sessions/{identity}"
            with server_for(DemoStore(path), TOKEN, 0) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()

                def request(method, route=endpoint, data=None, **headers):
                    request_headers = {"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json", **headers}
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    try:
                        conn.request(method, route, None if data is None else json.dumps(data), request_headers)
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    finally:
                        conn.close()

                try:
                    value = fixture(identity)
                    self.assertEqual(request("GET", "/api/demo/v1/health")[0], 200)
                    self.assertEqual(request("PUT", data=value, Origin="http://other.invalid")[0], 403)
                    self.assertEqual(request("GET", Authorization="Bearer wrong")[0], 401)
                    self.assertEqual(request("PUT", data=fixture(str(uuid4())))[0], 400)
                    self.assertEqual(request("PUT", data=value)[0], 201)
                    self.assertEqual(request("PUT", data=value)[0], 200)
                    self.assertEqual(request("GET")[1]["modalities"]["webcam"]["observations_retained"], False)
                    value["timing"]["game_anchors"][0].update(tMs=8, browserMs=108)
                    self.assertEqual(request("PUT", data=value)[0], 409)
                finally:
                    server.shutdown()
                    thread.join()
            self.assertIsNotNone(DemoStore(path).get(identity))


if __name__ == "__main__":
    unittest.main()
