"""EEG metadata and sample contracts shared by future acquisition adapters."""
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class Device(StrEnum):
    CGX_QUICK_32R = "CGX Quick-32r"
    EPOC_X = "Emotiv EPOC X"
    EPOC_PLUS = "Emotiv EPOC Plus"


class Assessment(StrEnum):
    YES = "yes"
    NO = "no"
    UNDETERMINED = "undetermined"


class Recruitment(StrEnum):
    ADHD_REFERRAL = "adhd_referral"
    COMPARISON = "comparison"


@dataclass(frozen=True)
class Participant:
    key: str = field(repr=False)
    recruitment: Recruitment
    assessment: Assessment


@dataclass(frozen=True)
class Recording:
    participant: Participant = field(repr=False)
    condition: str
    session_key: str = field(repr=False)
    path: Path = field(repr=False)
    device: Device


@dataclass(frozen=True)
class EEGMetadata:
    device: Device
    rate_hz: int
    scalp_channels: tuple[str, ...]
    auxiliary_columns: tuple[str, ...]
    column_count: int
    expected_rows: int | None
    time_origin: str
    reference: str = "unverified"
    units: str = "uV"


@dataclass(frozen=True)
class EEGSample:
    timestamp_s: float = field(repr=False)
    counter: int = field(repr=False)
    scalp_uv: tuple[float, ...] = field(repr=False)
    original_timestamp_s: float | None = field(default=None, repr=False)
