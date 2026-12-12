"""In-memory monitor state and the Phase 4 pipeline adapter."""

from bisect import bisect_left
from time import monotonic
from uuid import UUID, uuid4

import numpy as np

from qraftnet.acquisition.replay import ArchivedEEG
from qraftnet.acquisition.virtual import AcquisitionSource, Fault, Simulation, State, StateError, VirtualEEG
from qraftnet.eeg.features import FEATURES, aggregate_recording, extract_window
from qraftnet.eeg.preprocessing import Coverage, Settings, assess


PREVIEW_SECONDS = 20


def simulation_from_json(body):
    """Convert the versioned HTTP request into a validated configuration."""
    if not isinstance(body, dict):
        raise ValueError("expected a JSON object")
    config = body.copy()
    for key in ("channels", "band_amplitudes_uv", "faults"):
        if key in config and not isinstance(config[key], list):
            raise ValueError(f"{key} must be an array")
    for key in ("channels", "band_amplitudes_uv"):
        if key in config:
            config[key] = tuple(config[key])
    faults = []
    for entry in config.pop("faults", []):
        if not isinstance(entry, dict):
            raise ValueError("each fault must be an object")
        fault = entry.copy()
        channels = fault.pop("channels", [])
        if not isinstance(channels, list):
            raise ValueError("fault channels must be an array")
        faults.append(Fault(**fault, channels=tuple(channels)))
    return Simulation(**config, faults=tuple(faults))


def _list_with_nulls(values):
    return np.where(np.isfinite(values), values, None).tolist()


class Monitor:
    def __init__(self, clock=monotonic):
        self._clock = clock
        self._device: AcquisitionSource = VirtualEEG(Simulation(), clock)
        self._clock_id = str(uuid4())
        self._session_id = None
        self._packets = []
        self._quality = None
        self._features = None
        self._last_analysis = -float("inf")
        self._finished = False

    def connect(self):
        self._device.connect()

    def disconnect(self):
        self._advance()
        self._device.disconnect()
        self._advance()

    def start(self, config, session_id=None):
        if session_id is not None:
            if not isinstance(session_id, str):
                raise ValueError("session_id must be a canonical UUID4")
            identity = UUID(session_id)
            if identity.version != 4 or str(identity) != session_id:
                raise ValueError("session_id must be a canonical UUID4")
        self._require_idle()
        if session_id is not None and session_id == self._session_id:
            raise StateError("session_id is already assigned")
        self._begin(VirtualEEG(config, self._clock), session_id)

    def start_replay(self, catalog, token):
        self._require_idle()
        self._begin(catalog.open(token, self._clock))

    def _require_idle(self):
        self._advance()
        if self._device.state != State.CONNECTED:
            raise StateError("the device must be connected and idle")

    def _begin(self, device: AcquisitionSource, session_id=None):
        device.connect()
        device.start()
        self._device = device
        self._session_id = session_id if session_id is not None else str(uuid4())
        self._packets.clear()
        self._quality = None
        self._features = None
        self._last_analysis = -float("inf")
        self._finished = False

    def stop(self, session_id=None):
        if session_id is not None and (not self._session_id or session_id != self._session_id):
            raise StateError("session_id does not match the active or retained acquisition")
        self._advance()
        self._device.stop()
        self._advance()

    def _advance(self):
        self._packets.extend(self._device.read())
        if self._session_id is None or self._finished:
            return
        now = self._clock()
        self._finished = self._device.state != State.STREAMING
        if self._finished or now - self._last_analysis >= 1:
            self._analyze()
            self._last_analysis = now

    def _analyze(self):
        metadata = self._device.metadata
        rate = metadata.rate_hz
        packets = self._packets
        if not self._finished:
            packets = self._recent(PREVIEW_SECONDS)
        settings = (Settings.for_device(metadata) if isinstance(self._device, ArchivedEEG)
                    else Settings(gap_s=1.5 / rate, counter_modulus=rate))
        coverage = Coverage()
        feature_windows = []
        latest = None
        for window in assess((packet.sample for packet in packets), metadata, settings, coverage):
            if not window.usable:
                continue
            values = extract_window(window, rate)
            feature_windows.append(values)
            latest = {
                "start_s": packets[window.start].sample.timestamp_s,
                "end_s": packets[window.stop - 1].sample.timestamp_s + 1 / rate,
                "playback_start_s": packets[window.start].elapsed_s,
                "playback_end_s": packets[window.stop - 1].elapsed_s + 1 / rate,
                "values": _list_with_nulls(values),
            }
        self._quality = {
            "analyzed_samples": coverage.rows,
            "usable_samples": coverage.usable_samples,
            "usable_fraction": coverage.usable_samples / coverage.rows if coverage.rows else None,
            "valid_windows": coverage.usable_windows,
            "rejected_windows": coverage.windows - coverage.usable_windows,
            "stream_reasons": {name: count for name, count in coverage.reasons.items() if count},
            "channel_reasons": dict(coverage.channel_reasons),
            "rejected_window_reasons": dict(coverage.rejected_window_reasons),
            "provisional": not self._finished,
            "preview_seconds": None if self._finished else PREVIEW_SECONDS,
        }
        recording = None
        if self._finished and feature_windows:
            result = aggregate_recording(np.stack(feature_windows))
            recording = {
                "median": _list_with_nulls(result.median),
                "valid_window_counts": result.valid_window_counts.tolist(),
            }
        self._features = {
            "names": FEATURES, "channels": metadata.scalp_channels,
            "latest_valid_window": latest, "recording_summary": recording,
            "provisional": not self._finished,
        }

    def _recent(self, seconds):
        first = bisect_left(self._packets, self._device.elapsed_s - seconds, key=lambda packet: packet.elapsed_s)
        return self._packets[first:]

    def snapshot(self):
        self._advance()
        device = self._device
        metadata = device.metadata
        due = device.scheduled_samples
        recent = self._recent(2)
        latest = self._packets[-1] if self._packets else None
        archived = isinstance(device, ArchivedEEG)
        return {
            "schema": "qraftnet-eeg-monitor-v1",
            "source": {"kind": device.origin,
                       "label": "ARCHIVED BALLADEER REPLAY" if archived else "SIMULATED EEG",
                       "device": metadata.device, "reference": metadata.reference,
                       "channel_names": metadata.scalp_channels, "rate_hz": metadata.rate_hz,
                       "units": metadata.units, "clock": metadata.time_origin,
                       **({"recording_id": device.token, "recording_label": device.label,
                           "expected_rows": metadata.expected_rows,
                           "auxiliary_columns": metadata.auxiliary_columns,
                           "column_count": metadata.column_count} if archived else {})},
            "historical_game": device.historical_game if archived else None,
            "connection": device.state.value,
            "timing": {"clock_domain": ("replay_playback_monotonic_seconds" if archived
                                       else "simulator_monotonic_seconds"), "clock_id": self._clock_id,
                       "acquisition_started_s": device.started_at_s, "server_monotonic_s": self._clock()},
            "session": {
                "id": self._session_id,
                "planned_duration_s": device.duration_s,
                "playback_elapsed_s": device.elapsed_s,
                "scheduled_samples": due, "delivered_samples": len(self._packets),
                "missing_samples": None if archived else due - len(self._packets),
                "status": ("idle" if self._session_id is None else "completed" if device.completed
                           else "stopped" if self._finished else "running"),
            },
            "latest_samples": [
                {"sequence": packet.sequence, "timestamp_s": packet.sample.timestamp_s,
                 "original_timestamp_s": packet.sample.original_timestamp_s,
                 "counter": packet.sample.counter, "playback_elapsed_s": packet.elapsed_s,
                 "values_uv": [value if np.isfinite(value) else None for value in packet.sample.scalp_uv]}
                for packet in recent
            ],
            "quality": self._quality,
            "features": self._features,
            "availability": {
                "live_signal": (device.state == State.STREAMING and latest is not None
                                and device.elapsed_s - latest.elapsed_s <= .25
                                and any(np.isfinite(latest.sample.scalp_uv))),
                "features": self._features is not None and self._features["latest_valid_window"] is not None,
                "prediction": False,
            },
            "compatibility": {"model_compatible": False, "reason": (
                "historical_inference_not_evaluated" if archived else "unsupported_recording_origin")},
        }
