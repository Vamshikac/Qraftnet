from contextlib import closing
import copy
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from uuid import uuid4

from qraftnet.api.demo_store import DemoReportStore, ReportConflict
from qraftnet.reporting.demo import build_report
from scripts.run_demo_portal import PortalServer, REPORTS


def sample():
    key = str(uuid4())
    return {
        "schema": "qraftnet-demo-session-v1", "purpose": "local_integration_demo",
        "session_id": key, "status": "completed",
        "modalities": {
            "behaviour": {"source": "astro_rescue", "availability": "available", "features": {
                "feature_schema": "astro-rescue-behavior-1", "purpose": "synthetic_demo",
                "session_id": key, "protocol": "astro-rescue-0.3", "session": {
                    "status": "completed", "planned_rounds": 12, "completed_rounds": 12, "scored_ms": 240_000,
                    "metrics": {"hits": 12, "omissions": 60, "commissions": 2, "interaction_rate": 3.5},
                },
            }},
            "eeg": {"source": "synthetic", "availability": "available", "reason": None, "state": {
                "source": {"kind": "synthetic", "rate_hz": 128}, "session": {"id": key, "delivered_samples": 30720},
                "quality": {"valid_windows": 118, "rejected_windows": 2, "usable_fraction": .96, "provisional": False},
                "feature_available": True,
            }},
            "webcam": {"availability": "unavailable", "compatibility": "not_evaluated",
                       "reason": "webcam_adapter_unavailable"},
        },
        "timing": {"status": "estimated_software_clock_mapping", "game_anchors": [{}] * 38, "round_trip_ms": 2.5},
        "prediction": {"available": False, "reason": "live_demo_outside_retrospective_model_domain"},
    }


class DemoPortalTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "reports.sqlite3"
        self.store = DemoReportStore(self.path)

    def test_immutable_report_persists_and_retries_are_idempotent(self):
        first = sample()
        saved, created = self.store.save(first)
        self.assertTrue(created)
        self.assertEqual(saved["gameplay"]["scored_seconds"], 240)
        self.assertEqual(saved["eeg"]["quality"]["valid_windows"], 118)
        self.assertFalse(saved["prediction_available"])
        self.assertEqual(self.store.save(first), (saved, False))
        reopened = DemoReportStore(self.path)
        self.assertEqual(reopened.get(first["session_id"]), saved)
        self.assertEqual(len(reopened.recent()), 1)
        different = copy.deepcopy(first)
        different["modalities"]["behaviour"]["features"]["session"]["metrics"]["commissions"] = 3
        with self.assertRaises(ReportConflict):
            reopened.save(different)
        self.assertEqual(reopened.get(first["session_id"]), saved)

    def test_rejects_archive_foreign_session_predictions_and_invalid_game_counts(self):
        for change in ("archive", "foreign", "prediction", "invalid_game"):
            value = sample()
            eeg = value["modalities"]["eeg"]["state"]
            if change == "archive":
                eeg["source"]["kind"] = "balladeer_lossless_replay"
            elif change == "foreign":
                eeg["session"]["id"] = str(uuid4())
            elif change == "prediction":
                value["prediction"] = {"available": True, "probability": .9}
            else:
                value["modalities"]["behaviour"]["features"]["session"]["metrics"]["hits"] = 80
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.store.save(value)
        self.assertEqual(self.store.recent(), [])

    def test_family_round_results_match_saved_session_totals(self):
        value = sample()
        game = value["modalities"]["behaviour"]["features"]
        game["missions"] = [
            {"block_id": planet, "rounds": [
                {"round_id": f"{planet}-{index}", "status": "completed", "scored_ms": 20_000,
                 "metrics": {"hits": 1, "omissions": 5, "commissions": int(planet == "lumen" and index < 3)}}
                for index in range(1, 4)
            ]} for planet in ("lumen", "aqua", "ember", "nebula")
        ]
        projected, _ = self.store.save(value)
        rounds = projected["gameplay"]["round_results"]
        self.assertEqual(len(rounds), 12)
        self.assertEqual(rounds[0]["metrics"], {"hits": 1, "omissions": 5, "commissions": 1})
        self.assertEqual(rounds[-1]["round_id"], "nebula-3")
        game["missions"][-1]["rounds"][-1]["metrics"].update(hits=2, omissions=4)
        with self.assertRaisesRegex(ValueError, "inconsistent_game_round_totals"):
            build_report(value)

    def test_only_projected_fields_are_persisted(self):
        value = sample()
        value["participant_name"] = "ignore-test-name"
        value["timing"]["game_anchors"] = [{"raw_time": 1234, "raw": "ignore-test-anchor"}]
        value["modalities"]["eeg"]["state"]["latest_samples"] = ["ignore-test-waveform"]
        value["modalities"]["webcam"] = {
            "availability": "available", "compatibility": "not_evaluated", "schema": "qraftnet-webcam-summary-v1",
            "metrics": [{"name": "sampled_frames", "unit": "frames", "value": 16},
                        {"name": "usable_pose_fraction", "unit": "fraction", "value": .75},
                        {"name": "unknown", "unit": "ignore-test-unit", "value": 12}],
            "frames": ["ignore-test-video"],
        }
        saved, _ = self.store.save(value)
        self.assertEqual(saved["webcam"]["metrics"], {"sampled_frames": 16, "usable_pose_fraction": .75})
        self.assertNotIn("ignore-test", json.dumps(saved))
        self.assertEqual(saved["timing"]["anchor_count"], 1)

    def test_incomplete_and_unavailable_modalities_are_explicit(self):
        value = sample()
        value["status"] = "incomplete"
        game = value["modalities"]["behaviour"]
        game["availability"] = "unavailable"
        game["features"]["session"].update(status="incomplete", completed_rounds=0, scored_ms=0, metrics=None)
        value["modalities"]["eeg"].update(availability="unavailable", reason="simulator_busy", state=None)
        value["timing"]["status"] = "unavailable"
        report = build_report(value)
        self.assertEqual(report["status"], "incomplete")
        self.assertIsNone(report["gameplay"]["metrics"])
        self.assertEqual(report["eeg"]["reason"], "simulator_busy")
        self.assertIsNone(report["timing"]["round_trip_ms"])
        self.assertEqual(report["webcam"]["reason"], "webcam_adapter_unavailable")

    def test_scored_webcam_association_and_derived_values(self):
        value = sample()
        scope = {
            "sampled_frames": 4, "tracked_frames": 3, "failed_image_frames": 1,
            "orientation_frames": 3,
            "orientation": {axis: {"mean": -2.0, "min": -12.0, "max": 8.0, "latest": -2.0}
                            for axis in ("yaw", "pitch", "roll")},
            "near_neutral_s": .2, "away_from_neutral_s": 0,
            "movement_observed_s": .2, "movement_events": 1,
        }
        value["timing"]["game_anchors"] = [{"eventType": "round_start", "roundId": "lumen-1"},
                                           {"eventType": "timeout", "roundId": "lumen-1"}]
        value["modalities"]["webcam"] = {
            "availability": "available", "compatibility": "not_evaluated", "schema": "qraftnet-webcam-summary-v1",
            "metrics": [{"name": "sampled_frames", "value": 4, "unit": "frames"}],
            "scored": {"schema": "qraftnet-scored-webcam-v1", "calibration": "ready", "session": scope,
                       "rounds": [{"round_id": "lumen-1", **scope, "raw": "private-test-data"}]},
        }
        report = build_report(value)["webcam"]["scored"]
        self.assertEqual(report["session"]["tracking_coverage"], .75)
        self.assertEqual(report["session"]["movements_per_minute"], 300)
        self.assertEqual(report["session"]["orientation"]["yaw"]["mean"], -2)
        self.assertEqual(report["session"]["away_from_neutral_s"], 0)
        self.assertEqual(report["rounds"][0]["game_status"], "completed")
        self.assertNotIn("raw", report["rounds"][0])
        value["modalities"]["webcam"]["scored"]["rounds"][0]["round_id"] = "lumen-2"
        with self.assertRaises(ValueError):
            build_report(value)

    def test_archival_report_uses_only_matching_server_playback(self):
        value = sample()
        playback_id = str(uuid4())
        value.update(selected_eeg_source="archive", historical_playback_id=playback_id)
        eeg = value["modalities"]["eeg"]
        eeg.update(availability="unavailable", reason="simulator_disabled_for_demo", state=None)
        state = {
            "source": {"kind": "balladeer_lossless_replay", "rate_hz": 128, "recording_label": "Recording 01"},
            "session": {"id": str(uuid4()), "status": "stopped", "delivered_samples": 1024},
            "availability": {"features": True}, "quality": None,
            "features": {"names": ["spectral_entropy", "alpha_relative_power"],
                         "latest_valid_window": {"values": [[.4, .125], [.6, .375]]}},
            "latest_samples": ["private-test-waveform"], "historical_game": {"private": "private-test-game"},
        }
        self.assertIsNone(build_report(value, state)["historical_eeg"])
        state["session"]["id"] = playback_id
        report = build_report(value, state)
        self.assertEqual(report["eeg"]["availability"], "unavailable")
        self.assertEqual(report["historical_eeg"]["playback_id"], playback_id)
        self.assertEqual(report["historical_eeg"]["feature_summary"]["mean_latest_window_spectral_entropy"], .5)
        self.assertEqual(report["historical_eeg"]["feature_summary"]["mean_latest_window_alpha_relative_power"], .25)
        self.assertNotIn("private-test", json.dumps(report))

    def test_http_routes_reuse_modules_and_enforce_local_report_contract(self):
        with PortalServer(0, self.store) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
            thread.start()
            try:
                with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=5)) as client:
                    def request(path, body=None, headers=None):
                        client.request("GET" if body is None else "POST", path,
                                       None if body is None else json.dumps(body),
                                       headers or {"Content-Type": "application/json"})
                        response = client.getresponse()
                        return response.status, response.read()

                    for route in ("/", "/integration/", "/game/", "/webcam/", "/monitor/", "/assessment/"):
                        self.assertEqual(request(route)[0], 200)
                    portal = request("/")[1]
                    assessment = request("/assessment/")[1]
                    self.assertIn(b'href="/assessment/', portal)
                    self.assertNotIn(b'id="demo"', portal)
                    self.assertIn(b'<base href="/game/">', assessment)
                    self.assertIn(b'id="launch"', assessment)
                    self.assertNotIn(b'id="game"', assessment)
                    self.assertEqual(json.loads(request("/api/eeg/v1/replay-catalog")[1])["recordings"], [])
                    submission = sample()
                    self.assertEqual(request(REPORTS, submission, {"Origin": "https://example.net"})[0], 403)
                    self.assertEqual(request(REPORTS, submission)[0], 201)
                    self.assertEqual(request(REPORTS, submission)[0], 200)
                    self.assertEqual(len(json.loads(request(REPORTS)[1])["reports"]), 1)
                    self.assertEqual(request(REPORTS + "/" + submission["session_id"])[0], 200)
                    self.assertEqual(request(REPORTS + "/unknown")[0], 404)
                    self.assertEqual(request("/.git/config")[0], 404)
            finally:
                server.shutdown()
                thread.join()
