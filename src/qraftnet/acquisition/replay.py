"""Pace native BALLADEER Emotiv packets without rewriting the archive clock."""

from bisect import bisect_right
from dataclasses import dataclass, field
from itertools import islice
from random import SystemRandom
from time import monotonic
from uuid import uuid4

from qraftnet.acquisition.virtual import Packet, State, StateError
from qraftnet.contracts.eeg import Device, EEGMetadata, Recording
from qraftnet.ingestion.balladeer import DatasetError

CONDITION = "AttentionRobotsDesktop"
MAX_ROWS = 61_440
MAX_SECONDS = 420


@dataclass(frozen=True)
class _Entry:
    token: str
    label: str
    recording: Recording = field(repr=False)
    metadata: EEGMetadata
    game: dict | None = field(repr=False)


class ReplayCatalog:
    """Safe public labels for opted-in, read-only local recordings."""

    def __init__(self, dataset, behaviour=()):
        self._dataset = dataset
        games = {(row.participant, row.session): row for row in behaviour}
        candidates = []
        for recording in dataset.inventory().recordings:
            if recording.condition != CONDITION or recording.device != Device.EPOC_X:
                continue
            try:
                meta = dataset.metadata(recording)
            except DatasetError:
                continue
            if meta.rate_hz == 128 and meta.expected_rows is not None and meta.expected_rows <= MAX_ROWS:
                candidates.append((recording, meta))
        SystemRandom().shuffle(candidates)
        self._entries = {}
        for index, (recording, meta) in enumerate(candidates, start=1):
            row = games.get((recording.participant.key, recording.session_key))
            game = None if row is None else {
                "source": "balladeer_robots_summary", "pairing": "verified_participant_task_session_folder",
                "working_speed_by_block": row.values[:4], "omissions_by_block": row.values[4:8],
                "commissions_by_block": row.values[8:12], "hits_by_block": row.hits,
            }
            token = str(uuid4())
            self._entries[token] = _Entry(token, f"Recording {index:02d}", recording, meta, game)

    def choices(self):
        return [{"id": entry.token, "label": entry.label, "device": entry.metadata.device.value,
                 "rate_hz": entry.metadata.rate_hz, "same_session_game_available": entry.game is not None}
                for entry in self._entries.values()]

    def open(self, token, clock=monotonic):
        if not isinstance(token, str) or token not in self._entries:
            raise DatasetError("unknown_archived_recording")
        entry = self._entries[token]
        with_samples = self._dataset.samples(entry.recording)
        try:
            samples = tuple(islice(with_samples, MAX_ROWS + 1))
        finally:
            with_samples.close()
        if not samples or len(samples) != entry.metadata.expected_rows or len(samples) > MAX_ROWS:
            raise DatasetError("archived_recording_row_count_mismatch")
        return ArchivedEEG(entry.metadata, samples, token=entry.token, label=entry.label,
                           historical_game=entry.game, clock=clock)


class ArchivedEEG:
    origin = "balladeer_lossless_replay"

    def __init__(self, metadata, samples, *, token, label, historical_game=None, clock=monotonic):
        self.metadata = metadata
        self.token = token
        self.label = label
        self.historical_game = historical_game
        self._clock = clock
        first = samples[0].timestamp_s
        offsets = tuple(sample.timestamp_s - first for sample in samples)
        if any(right <= left for left, right in zip(offsets, offsets[1:])):
            raise DatasetError("archived_timestamp_order_invalid")
        self.duration_s = offsets[-1] + 1 / metadata.rate_hz
        if self.duration_s > MAX_SECONDS:
            raise DatasetError("archived_recording_exceeds_playback_budget")
        self._offsets = offsets
        self._packets = tuple(Packet(index, sample, elapsed)
                              for index, (sample, elapsed) in enumerate(zip(samples, offsets, strict=True)))
        self.state = State.DISCONNECTED
        self.started_at_s = None
        self.elapsed_s = 0.0
        self.scheduled_samples = 0
        self.completed = False

    def connect(self):
        if self.state == State.DISCONNECTED:
            self.state = State.CONNECTED

    def disconnect(self):
        self.state = State.DISCONNECTED

    def start(self):
        if self.state != State.CONNECTED:
            raise StateError("connect the device before starting replay")
        self.started_at_s = self._clock()
        self.elapsed_s = 0.0
        self.scheduled_samples = 0
        self.completed = False
        self.state = State.STREAMING

    def stop(self):
        if self.state == State.STREAMING:
            self.state = State.CONNECTED

    def read(self):
        if self.state != State.STREAMING:
            return ()
        self.elapsed_s = min(self.duration_s, max(0.0, self._clock() - self.started_at_s))
        end = bisect_right(self._offsets, self.elapsed_s, lo=self.scheduled_samples)
        due = self._packets[self.scheduled_samples:end]
        self.scheduled_samples = end
        if self.elapsed_s >= self.duration_s:
            self.completed = True
            self.stop()
        return due
