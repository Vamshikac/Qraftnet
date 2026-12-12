"""Seeded synthetic EEG and the acquisition interface used by the monitor."""

from dataclasses import dataclass
from enum import StrEnum
import math
from random import Random
from time import monotonic
from typing import Protocol

from qraftnet.contracts.eeg import EEGMetadata, EEGSample


class State(StrEnum):
    DISCONNECTED = "disconnected"
    CONNECTED = "connected"
    STREAMING = "streaming"


@dataclass(frozen=True)
class StreamMetadata:
    device: str
    rate_hz: int
    scalp_channels: tuple[str, ...]
    time_origin: str
    reference: str
    units: str = "uV"


@dataclass(frozen=True)
class Packet:
    sequence: int
    sample: EEGSample
    elapsed_s: float


class AcquisitionSource(Protocol):
    @property
    def origin(self) -> str: ...
    @property
    def metadata(self) -> StreamMetadata | EEGMetadata: ...
    @property
    def state(self) -> State: ...
    @property
    def duration_s(self) -> float: ...
    @property
    def elapsed_s(self) -> float: ...
    @property
    def started_at_s(self) -> float | None: ...
    @property
    def scheduled_samples(self) -> int: ...
    @property
    def completed(self) -> bool: ...
    def connect(self) -> None: ...
    def disconnect(self) -> None: ...
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def read(self) -> tuple[Packet, ...]: ...


class StateError(ValueError):
    """The requested acquisition transition is unavailable."""


@dataclass(frozen=True)
class Fault:
    kind: str
    start_s: float
    duration_s: float
    channels: tuple[str, ...] = ()
    every: int = 16


FREQUENCIES_HZ = (2, 6, 10, 20)
BANDS = ("delta", "theta", "alpha", "beta")


def _bounded(value, low, high):
    return type(value) in (int, float) and low <= value <= high


@dataclass(frozen=True)
class Simulation:
    rate_hz: int = 128
    duration_s: float = 20
    channels: tuple[str, ...] = ("SIM-1", "SIM-2", "SIM-3", "SIM-4")
    seed: int = 42
    noise_uv: float = 2
    band_amplitudes_uv: tuple[float, ...] = (12, 9, 25, 7)
    faults: tuple[Fault, ...] = ()

    def __post_init__(self):
        if type(self.rate_hz) is not int or not 81 <= self.rate_hz <= 512:
            raise ValueError("rate_hz must be an integer between 81 and 512")
        if not _bounded(self.duration_s, 1, 420) or math.ceil(self.duration_s * self.rate_hz) > 61440:
            raise ValueError("duration_s must be between 1 and 420 and within the 61440-sample budget")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("seed must be an unsigned 32-bit integer")
        if not _bounded(self.noise_uv, 0, 2000):
            raise ValueError("noise_uv must be between 0 and 2000")
        if (not 1 <= len(self.channels) <= 16
                or any(not isinstance(name, str) or not name.strip() or len(name) > 24 for name in self.channels)
                or len(set(self.channels)) != len(self.channels)):
            raise ValueError("channels must contain 1 to 16 unique names of up to 24 characters")
        if len(self.band_amplitudes_uv) != len(BANDS) or any(
            not _bounded(value, 0, 2000) for value in self.band_amplitudes_uv
        ):
            raise ValueError("band_amplitudes_uv must contain four amplitudes between 0 and 2000")
        if len(self.faults) > 16:
            raise ValueError("at most 16 faults are supported")
        for fault in self.faults:
            if fault.kind not in ("interruption", "drop_samples", "flat", "missing_channel"):
                raise ValueError("unsupported fault kind")
            if (not _bounded(fault.start_s, 0, self.duration_s)
                    or not _bounded(fault.duration_s, 1 / self.rate_hz, self.duration_s)
                    or fault.start_s + fault.duration_s > self.duration_s + 1e-9):
                raise ValueError("fault times must fit within the session")
            if any(name not in self.channels for name in fault.channels):
                raise ValueError("fault channels must be configured channels")
            if fault.channels and fault.kind in ("interruption", "drop_samples"):
                raise ValueError("packet loss faults affect all channels")
            if type(fault.every) is not int or fault.every < 1:
                raise ValueError("fault every must be a positive integer")


class VirtualEEG:
    origin = "synthetic"

    def __init__(self, config: Simulation, clock=monotonic):
        self.config = config
        self.metadata = StreamMetadata("Virtual EEG", config.rate_hz, config.channels,
                                       "simulation_session_elapsed", "synthetic")
        self._clock = clock
        self.state = State.DISCONNECTED
        self.started_at_s = None
        self.scheduled_samples = 0
        self.completed = False

    def connect(self):
        if self.state == State.DISCONNECTED:
            self.state = State.CONNECTED

    @property
    def duration_s(self):
        return self.config.duration_s

    @property
    def elapsed_s(self):
        return self.scheduled_samples / self.metadata.rate_hz

    def start(self):
        if self.state != State.CONNECTED:
            raise StateError("connect the device before starting acquisition")
        self._random = Random(self.config.seed)
        self._phases = [[self._random.uniform(0, math.tau) for _ in BANDS]
                        for _ in self.config.channels]
        self.started_at_s = self._clock()
        self.scheduled_samples = 0
        self.completed = False
        self.state = State.STREAMING

    def stop(self):
        if self.state == State.STREAMING:
            self.state = State.CONNECTED

    def disconnect(self):
        self.state = State.DISCONNECTED

    def read(self):
        """Drain due packets. Sample timestamps follow the nominal device clock."""
        if self.state != State.STREAMING:
            return ()
        config = self.config
        elapsed = max(0, self._clock() - self.started_at_s)
        total = math.ceil(config.duration_s * config.rate_hz)
        due = min(total, math.floor(elapsed * config.rate_hz + 1e-9) + 1)
        packets = []
        for index in range(self.scheduled_samples, due):
            stamp = index / config.rate_hz
            faults = [fault for fault in config.faults if fault.start_s <= stamp < fault.start_s + fault.duration_s]
            # Consume noise at every tick, including drops, so faults do not alter later samples.
            values = [
                sum(amplitude * math.sin(math.tau * frequency * stamp + phase)
                    for amplitude, frequency, phase in zip(config.band_amplitudes_uv, FREQUENCIES_HZ, phases))
                + self._random.gauss(0, config.noise_uv)
                for phases in self._phases
            ]
            if any(fault.kind == "interruption" or (fault.kind == "drop_samples" and
                   (index - math.ceil(fault.start_s * config.rate_hz)) % fault.every == 0)
                   for fault in faults):
                continue
            for channel, name in enumerate(config.channels):
                kinds = {fault.kind for fault in faults if not fault.channels or name in fault.channels}
                if "missing_channel" in kinds:
                    values[channel] = math.nan
                elif "flat" in kinds:
                    values[channel] = 0.0
            packets.append(Packet(index, EEGSample(stamp, index % config.rate_hz, tuple(values)), stamp))
        self.scheduled_samples = due
        if elapsed >= config.duration_s:
            self.completed = True
            self.stop()
        return tuple(packets)
