from contextlib import contextmanager
from http.client import HTTPConnection
import json
from threading import Thread
import unittest
from uuid import uuid4

import numpy as np

from qraftnet.acquisition.monitor import Monitor, simulation_from_json
from qraftnet.acquisition.virtual import BANDS, FREQUENCIES_HZ, Fault, Simulation, State, StateError, VirtualEEG
from qraftnet.eeg.inference import summarize_completed_recording
from scripts.run_virtual_eeg import VirtualEEGServer


class VirtualEEGTests(unittest.TestCase):
    def setUp(self):
        self.now = 0

    def test_monitor_refuses_a_second_listener_on_the_same_port(self):
        with VirtualEEGServer(0) as server:
            with self.assertRaises(OSError):
                with VirtualEEGServer(server.server_port):
                    self.fail("A second EEG server accepted the occupied port")

    def device(self, **changes):
        source = VirtualEEG(Simulation(**changes), lambda: self.now)
        source.connect()
        source.start()
        return source

    def run_monitor(self, **changes):
        monitor = Monitor(clock=lambda: self.now)
        monitor.connect()
        config = Simulation(**changes)
        monitor.start(config)
        self.now += config.duration_s
        return monitor.snapshot()

    def test_pacing_rate_channel_order_and_seed(self):
        source = self.device(rate_hz=256, channels=("A", "B"), duration_s=2)
        reference = self.device(rate_hz=256, channels=("A", "B"), duration_s=2)
        different = self.device(rate_hz=256, channels=("A", "B"), duration_s=2, seed=43)
        packets = list(source.read())
        self.assertEqual(len(packets), 1)
        self.assertFalse(source.read())
        self.now = .5
        packets.extend(source.read())
        self.assertEqual(len(packets), 129)
        self.now = 2
        packets.extend(source.read())
        self.assertEqual(tuple(packets), reference.read())
        self.assertNotEqual(tuple(packets), different.read())
        self.assertEqual(len(packets), 512)
        self.assertEqual(source.state, State.CONNECTED)
        self.assertTrue(source.completed)
        self.assertEqual(source.metadata.scalp_channels, ("A", "B"))
        self.assertEqual(packets[-1].sample.timestamp_s, 511 / 256)
        self.assertEqual(packets[-1].sample.counter, 255)

    def test_all_four_configured_frequency_components(self):
        for index, (band, expected_hz) in enumerate(zip(BANDS, FREQUENCIES_HZ)):
            with self.subTest(band=band):
                amplitudes = tuple(20 if index == component else 0 for component in range(4))
                source = self.device(rate_hz=128, duration_s=2, noise_uv=0, band_amplitudes_uv=amplitudes)
                self.now += 2
                samples = [packet.sample.scalp_uv[0] for packet in source.read()]
                peak = np.argmax(abs(np.fft.rfft(samples)))
                self.assertEqual(peak / 2, expected_hz)

    def test_normal_signal_features_and_model_gate(self):
        state = self.run_monitor()
        self.assertEqual(state["source"]["kind"], "synthetic")
        self.assertEqual(state["session"]["scheduled_samples"], 2560)
        self.assertEqual(state["session"]["missing_samples"], 0)
        self.assertEqual(state["session"]["status"], "completed")
        self.assertGreater(state["quality"]["valid_windows"], 3)
        self.assertFalse(state["quality"]["provisional"])
        self.assertEqual(len(state["latest_samples"]), 256)
        features = state["features"]
        alpha = features["names"].index("alpha_power_uv2")
        beta = features["names"].index("beta_power_uv2")
        for channel in features["recording_summary"]["median"]:
            self.assertGreater(channel[alpha], channel[beta])
        self.assertFalse(state["availability"]["prediction"])
        self.assertFalse(state["compatibility"]["model_compatible"])
        device = VirtualEEG(Simulation())
        with self.assertRaisesRegex(ValueError, "unsupported_recording_origin"):
            summarize_completed_recording((), device.metadata, condition="AttentionRobotsDesktop", origin=device.origin)

    def test_high_noise_rejects_windows(self):
        state = self.run_monitor(noise_uv=500)
        self.assertEqual(state["quality"]["valid_windows"], 0)
        self.assertGreater(state["quality"]["rejected_window_reasons"]["amplitude_excursion"], 0)
        self.assertFalse(state["availability"]["features"])

    def test_periodic_missing_samples_and_gap_counts(self):
        faults = (Fault("drop_samples", 0, 8, every=32), Fault("interruption", 10, 2))
        state = self.run_monitor(faults=faults)
        self.assertEqual(state["session"]["missing_samples"], 32 + 256)
        reasons = state["quality"]["stream_reasons"]
        self.assertGreater(reasons["timestamp_gap"], 0)
        self.assertGreater(reasons["counter_discontinuity"], 0)
        self.assertGreater(reasons["short_span_samples"], 0)
        self.assertGreater(state["quality"]["valid_windows"], 0)

    def test_flat_and_disconnected_channel_preserve_schema(self):
        state = self.run_monitor(channels=("A", "B", "C", "D", "E"), faults=(Fault("flat", 0, 20, ("B",)),))
        self.assertGreater(state["quality"]["channel_reasons"]["flat_channel"], 0)
        self.assertGreater(state["quality"]["valid_windows"], 0)
        self.assertTrue(all(value is None for value in state["features"]["latest_valid_window"]["values"][1]))
        state = self.run_monitor(faults=(Fault("missing_channel", 0, 20, ("SIM-3",)),))
        self.assertGreater(state["quality"]["channel_reasons"]["missing_samples"], 0)
        self.assertIsNone(state["latest_samples"][-1]["values_uv"][2])
        json.dumps(state, allow_nan=False)

    def test_stop_disconnect_reconnect_and_session_reset(self):
        monitor = Monitor(clock=lambda: self.now)
        with self.assertRaises(StateError):
            monitor.start(Simulation())
        self.assertFalse(monitor.snapshot()["availability"]["live_signal"])
        monitor.connect()
        monitor.start(Simulation())
        self.now = 7
        before = monitor.snapshot()
        self.assertTrue(before["availability"]["live_signal"])
        with self.assertRaises(StateError):
            monitor.start(Simulation())
        monitor.disconnect()
        self.now = 15
        stopped = monitor.snapshot()
        self.assertEqual(stopped["connection"], "disconnected")
        self.assertEqual(stopped["session"]["status"], "stopped")
        self.assertEqual(stopped["session"]["delivered_samples"], before["session"]["delivered_samples"])
        self.assertFalse(stopped["availability"]["live_signal"])
        monitor.connect()
        monitor.start(Simulation())
        after = monitor.snapshot()
        self.assertNotEqual(after["session"]["id"], before["session"]["id"])
        self.assertEqual(after["latest_samples"][0]["sequence"], 0)
        monitor.stop()
        self.assertEqual(monitor.snapshot()["connection"], "connected")

    def test_fully_missing_signal_is_distinct_from_disconnection(self):
        monitor = Monitor(clock=lambda: self.now)
        monitor.connect()
        monitor.start(Simulation(faults=(Fault("interruption", 0, 4),)))
        self.now = 2
        state = monitor.snapshot()
        self.assertEqual(state["connection"], "streaming")
        self.assertFalse(state["availability"]["live_signal"])
        self.assertFalse(state["latest_samples"])
        self.now = 5
        self.assertTrue(monitor.snapshot()["availability"]["live_signal"])

    def test_preview_is_bounded_and_final_quality_covers_full_session(self):
        monitor = Monitor(clock=lambda: self.now)
        monitor.connect()
        monitor.start(Simulation(duration_s=40))
        self.now = 35
        live = monitor.snapshot()
        self.assertEqual(live["quality"]["preview_seconds"], 20)
        self.assertEqual(live["quality"]["analyzed_samples"], 20 * 128)
        self.assertGreater(live["features"]["latest_valid_window"]["start_s"], 15)
        monitor.stop()
        final = monitor.snapshot()
        self.assertIsNone(final["quality"]["preview_seconds"])
        self.assertEqual(final["quality"]["analyzed_samples"], 35 * 128 + 1)
        self.assertGreater(final["quality"]["valid_windows"], live["quality"]["valid_windows"])

    def test_configuration_validation(self):
        for config in ({"rate_hz": 80}, {"duration_s": float("nan")}, {"channels": ["A", "A"]},
                       {"seed": True}, {"noise_uv": -1}, {"faults": {"kind": "flat"}},
                       {"faults": [{"kind": "flat", "start_s": 0, "duration_s": 2, "channels": ["unknown"]}]}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                simulation_from_json(config)

    @contextmanager
    def http_client(self):
        with VirtualEEGServer(0, Monitor(clock=lambda: self.now)) as server:
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
            thread.start()
            client = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            try:
                yield client
            finally:
                client.close()
                server.shutdown()
                thread.join()

    def test_http_contract(self):
        with self.http_client() as client:
            def request(action, body=None, headers=None):
                client.request("GET" if body is None else "POST", "/api/eeg/v1/" + action,
                               None if body is None else json.dumps(body), headers or {"Content-Type": "application/json"})
                response = client.getresponse()
                return response.status, json.loads(response.read())

            code, state = request("state")
            self.assertEqual((code, state["schema"], state["connection"]),
                             (200, "qraftnet-eeg-monitor-v1", "disconnected"))
            self.assertEqual(request("start", {})[0], 409)
            self.assertEqual(request("connect", {}, {"Origin": "https://example.test"})[0], 403)
            self.assertEqual(request("connect", {})[0], 200)
            self.assertEqual(request("start", {"rate_hz": 30})[0], 400)
            self.assertEqual(request("start", {"rate_hz": 256, "duration_s": 8})[0], 200)
            self.now = 7
            code, state = request("state")
            self.assertEqual(code, 200)
            self.assertTrue(state["availability"]["live_signal"])
            self.assertTrue(state["availability"]["features"])
            code, state = request("disconnect", {})
            self.assertEqual(code, 200)
            self.assertEqual(state["connection"], "disconnected")
            self.assertFalse(state["availability"]["prediction"])

    def test_shared_session_clock_and_scoped_stop(self):
        with self.http_client() as client:
            def request(action, body=None):
                client.request("GET" if body is None else "POST", "/api/eeg/v1/" + action,
                               None if body is None else json.dumps(body), {"Content-Type": "application/json"})
                response = client.getresponse()
                return response.status, json.loads(response.read())

            key = str(uuid4())
            self.assertEqual(request("connect", {})[0], 200)
            self.assertEqual(request("start", {"session_id": "invalid"})[0], 400)
            self.assertEqual(request("start", {"rate_hz": 512, "duration_s": 420})[0], 400)
            status, started = request("start", {"session_id": key, "duration_s": 420})
            self.assertEqual(status, 200)
            self.assertEqual(started["session"]["id"], key)
            self.assertEqual(started["timing"]["acquisition_started_s"], 0)
            self.now = 8
            self.assertEqual(request("stop", {"session_id": str(uuid4())})[0], 409)
            self.assertEqual(request("state")[1]["session"]["status"], "running")
            status, finished = request("stop", {"session_id": key})
            self.assertEqual(status, 200)
            self.assertEqual(finished["session"]["status"], "stopped")
            self.assertEqual(finished["timing"]["server_monotonic_s"], 8)
            self.assertEqual(finished["timing"]["clock_id"], started["timing"]["clock_id"])
            self.assertTrue(finished["availability"]["features"])
            self.assertFalse(finished["compatibility"]["model_compatible"])
