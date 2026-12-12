import copy
import json
import os
from pathlib import Path
import unittest

from qraftnet.behavior.features import _target_positions, extract_behavior_features


def demo():
    round_ = {"id": "lumen-1", "layout": "balanced-v1", "durationMs": 20000, "seed": 48271,
              "columns": 6, "targets": 6, "antennaOnly": 8, "stripesOnly": 8, "neither": 2}
    return {"schemaVersion": 2, "purpose": "synthetic_demo", "protocol": {
        "version": "astro-rescue-0.2", "blocks": [{"id": "lumen", "rounds": [round_]}],
    }, "events": []}


def append(raw, kind, time, scoped=False, **details):
    raw["events"].append({"seq": len(raw["events"]) + 1, "tMs": time, "type": kind,
                          "blockId": "lumen" if scoped else None,
                          **({"roundId": "lumen-1"} if scoped else {}), **details})


class BehaviorFeaturesTests(unittest.TestCase):
    def test_final_toggle_state_and_latency(self):
        raw = demo()
        cells = _target_positions(raw["protocol"]["blocks"][0]["rounds"][0], False)
        hit, = [key for key, state in cells.items() if state][:1]
        other = next(key for key, state in cells.items() if not state)
        append(raw, "session_start", 0)
        append(raw, "round_prepare", 30, True)
        append(raw, "round_start", 50, True, frameTMs=40)
        for time, item in [(150, hit), (350, other), (450, other)]:
            append(raw, "toggle", time, True, itemId=item)
        append(raw, "timeout", 20051, True)
        append(raw, "session_end", 20052, status="completed")
        session = extract_behavior_features(raw)["session"]
        metrics = session["metrics"]
        self.assertEqual((session["status"], session["scored_ms"]), ("completed", 20000))
        self.assertEqual([metrics[x] for x in ("hits", "omissions", "commissions", "deselections", "interaction_rate")],
                         [1, 5, 0, 1, 6])
        self.assertEqual(metrics["first_target_selection"]["median_ms"], 100)
        self.assertIsNone(metrics["first_target_selection"]["sample_sd_ms"])

    def test_unstarted_and_interrupted_are_not_no_response(self):
        raw = demo()
        session = extract_behavior_features(raw)["session"]
        self.assertIsNone(session["metrics"])
        self.assertEqual(session["not_started_rounds"], 1)
        append(raw, "session_start", 0)
        append(raw, "round_prepare", 10, True)
        append(raw, "interruption", 15, True, reason="hidden")
        append(raw, "session_end", 15, status="incomplete")
        result = extract_behavior_features(raw)
        self.assertIsNone(result["session"]["metrics"])
        self.assertEqual(result["session"]["interrupted_rounds"], 1)
        self.assertFalse(result["missions"][0]["rounds"][0]["quality"]["grid_onset_logged"])

    def test_early_timeout_and_invalid_events_are_rejected(self):
        raw = demo()
        append(raw, "session_start", 0)
        append(raw, "round_prepare", 10, True)
        append(raw, "round_start", 15, True)
        append(raw, "timeout", 20014, True)
        with self.assertRaises(ValueError):
            extract_behavior_features(raw)
        raw["events"][-1].update(type="toggle", tMs=20015, itemId="cell-1")
        with self.assertRaises(ValueError):
            extract_behavior_features(raw)
        bad = copy.deepcopy(raw)
        del bad["protocol"]["blocks"][0]["rounds"][0]["seed"]
        with self.assertRaises(ValueError):
            extract_behavior_features(bad)

    @unittest.skipUnless(os.environ.get("ASTRO_BROWSER_PARITY"), "Requires browser-generated parity exports")
    def test_browser_parity(self):
        path = Path(os.environ["ASTRO_BROWSER_PARITY"])
        cases = json.loads(path.read_text(encoding="utf-8-sig"))
        self.assertGreaterEqual(len(cases), 8)
        self.assertTrue({"full-varied-browser-session", "full-fixed-browser-session",
                         "interrupted-live-browser-session", "truncated-varied-browser-session"}
                        <= {case["name"] for case in cases})

        def compare(actual, expected):
            if isinstance(expected, dict):
                self.assertEqual(actual.keys(), expected.keys())
                for key in expected:
                    compare(actual[key], expected[key])
            elif isinstance(expected, list):
                self.assertEqual(len(actual), len(expected))
                for left, right in zip(actual, expected):
                    compare(left, right)
            elif isinstance(expected, float):
                self.assertAlmostEqual(actual, expected, places=8)
            else:
                self.assertEqual(actual, expected)

        for case in cases:
            with self.subTest(case=case["name"]):
                compare(extract_behavior_features(case["raw"]), case["expected"])
                if "capture" in case["raw"]:
                    tampered = copy.deepcopy(case["raw"])
                    tampered["capture"]["anchors"][0]["browserMs"] += 1
                    with self.assertRaises(ValueError):
                        extract_behavior_features(tampered)
                    tampered = copy.deepcopy(case["raw"])
                    tampered["events"][0]["sessionId"] = "foreign"
                    with self.assertRaises(ValueError):
                        extract_behavior_features(tampered)


if __name__ == "__main__":
    unittest.main()
