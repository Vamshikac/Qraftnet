"""Read-only adapter for the verified BALLADEER CSV release."""
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path

from qraftnet.contracts.eeg import Assessment, Device, EEGMetadata, EEGSample, Participant, Recording, Recruitment

CONDITIONS = ("AttentionRobotsDesktop", "Cognifit", "SlacklineLvl1", "SlacklineLvl6", "SlacklineLvl11")
CGX_CHANNELS = tuple("AF7 Fpz F7 Fz T7 FC6 Fp1 F4 C4 Oz CP6 Cz PO8 CP5 O2 O1 P3 P4 P7 P8 Pz PO7 T8 C3 Fp2 F3 F8 FC5 AF8".split())
EPOC_CHANNELS = tuple("AF3 F7 F3 FC5 T7 P7 O1 O2 P8 T8 FC6 F4 F8 AF4".split())
EPOC_DEVICES = {"EPOCX": Device.EPOC_X, "EPOCPLUS": Device.EPOC_PLUS}
RECRUITMENT = {1: Recruitment.ADHD_REFERRAL, 2: Recruitment.COMPARISON}


class DatasetError(Exception):
    """Exception with a stable reason code and no source paths or identities."""


@dataclass(frozen=True)
class Inventory:
    recordings: tuple[Recording, ...]
    exclusions: Counter[tuple[str, str]]


@dataclass(frozen=True)
class Validation:
    rows: int
    errors: Counter[str]
    warnings: Counter[str]

    @property
    def valid(self) -> bool:
        return not self.errors


def _read_participants(root: Path) -> dict[str, Participant]:
    try:
        path = root / "users_demographics.json"
        _inside(root, path)
        with path.open(encoding="utf-8-sig") as handle:
            rows = json.load(handle)
    except FileNotFoundError:
        raise DatasetError("missing_demographics") from None
    except (ValueError, OSError):
        raise DatasetError("unreadable_demographics") from None
    if not isinstance(rows, list) or not rows:
        raise DatasetError("malformed_demographics")
    subjects = {}
    for row in rows:
        try:
            key = row["user"]
            code = row["group"]
            if not isinstance(key, str) or not key or type(code) is not int:
                raise ValueError
            participant = Participant(key, RECRUITMENT[code], Assessment(row["diagnosed"]))
        except (KeyError, TypeError, ValueError):
            raise DatasetError("invalid_participant_metadata") from None
        if key in subjects:
            raise DatasetError("duplicate_participant_metadata")
        subjects[key] = participant
    return subjects


def _inside(root: Path, path: Path) -> None:
    if not path.resolve().is_relative_to(root):
        raise DatasetError("path_outside_dataset")


def _device(path: Path) -> Device | None:
    parts = path.stem.upper().split("_")
    if parts[1:3] == ["EEG", "CGX"]:
        return Device.CGX_QUICK_32R
    position = 2 if len(parts) > 1 and parts[1] in {"EEG", "COGNIFIT"} else 1
    if len(parts) > position:
        return EPOC_DEVICES.get(parts[position])
    return None


class BalladeerDataset:
    def __init__(self, directory: Path):
        self.root = directory.resolve()
        if self.root.is_relative_to(Path(__file__).resolve().parents[3]):
            raise DatasetError("dataset_inside_repository")
        if not self.root.is_dir():
            raise DatasetError("missing_dataset_directory")

    def inventory(self) -> Inventory:
        try:
            return self._inventory()
        except OSError:
            raise DatasetError("unreadable_dataset_directory") from None

    def _inventory(self) -> Inventory:
        participants = _read_participants(self.root)
        recordings = []
        exclusions = Counter()
        folders = {p.name: p for p in self.root.iterdir() if p.is_dir() and not p.name.startswith(".")}
        for key, folder in sorted(folders.items()):
            if key not in participants:
                exclusions["dataset", "unknown_participant_folder"] += 1
                continue
            for condition in CONDITIONS:
                activity = folder / condition
                if not activity.is_dir():
                    exclusions[condition, "missing_condition"] += 1
                    continue
                _inside(self.root, activity)
                sessions = sorted(path for path in activity.iterdir() if path.is_dir())
                if not sessions:
                    exclusions[condition, "missing_session"] += 1
                for session in sessions:
                    _inside(self.root, session)
                    if not session.name.isascii() or not session.name.isdecimal():
                        exclusions[condition, "invalid_session_directory"] += 1
                        continue
                    candidates = [
                        path for path in session.iterdir()
                        if path.is_file() and path.suffix.lower() == ".csv"
                        and not path.name.startswith(".") and _looks_like_eeg(path)
                    ]
                    if len(candidates) != 1:
                        reason = "missing_eeg" if not candidates else "ambiguous_eeg"
                        exclusions[condition, reason] += 1
                        continue
                    path = candidates[0]
                    _inside(self.root, path)
                    device = _device(path)
                    if path.name.split("_", 1)[0] != key:
                        exclusions[condition, "participant_filename_mismatch"] += 1
                    elif device is None or (device == Device.CGX_QUICK_32R) != condition.startswith("Slackline"):
                        exclusions[condition, "unsupported_device_condition"] += 1
                    else:
                        recordings.append(Recording(participants[key], condition, session.name, path, device))
        for key in participants.keys() - folders.keys():
            for condition in CONDITIONS:
                exclusions[condition, "missing_participant_folder"] += 1
        return Inventory(tuple(recordings), exclusions)

    @contextmanager
    def _open(self, recording: Recording):
        try:
            _inside(self.root, recording.path)
            with recording.path.open(encoding="utf-8-sig", newline="") as handle:
                reader = csv.reader(handle, strict=True)
                layout = _read_layout(recording.device, reader)
                yield layout, reader
        except FileNotFoundError:
            raise DatasetError("missing_eeg") from None
        except (UnicodeError, csv.Error, OSError):
            raise DatasetError("unreadable_eeg") from None

    def metadata(self, recording: Recording) -> EEGMetadata:
        with self._open(recording) as (layout, _):
            return layout.metadata

    def samples(self, recording: Recording) -> Iterator[EEGSample]:
        """Stream native samples. Raise a coded error if a sample cannot be decoded."""
        with self._open(recording) as (layout, reader):
            for row in reader:
                yield layout.decode(row)

    def quality_samples(self, recording: Recording) -> Iterator[EEGSample | None]:
        """Keep missing scalp cells as NaN and mark malformed rows as boundaries."""
        with self._open(recording) as (layout, reader):
            for row in reader:
                try:
                    yield layout.decode(row, allow_missing=True)
                except DatasetError:
                    yield None

    def validate(self, recording: Recording) -> Validation:
        """Scan the complete file, returning reason counts without sample data."""
        errors, warnings = Counter(), Counter()
        rows = valid_rows = 0
        first = previous = None
        try:
            with self._open(recording) as (layout, reader):
                for row in reader:
                    rows += 1
                    try:
                        sample = layout.decode(row)
                    except DatasetError as error:
                        errors[str(error)] += 1
                        previous = None
                        continue
                    valid_rows += 1
                    if first is None:
                        first = sample
                    if previous is not None:
                        dt = sample.timestamp_s - previous.timestamp_s
                        if dt <= 0:
                            errors["duplicate_timestamp" if dt == 0 else "backward_timestamp"] += 1
                        elif dt > 0.1:
                            warnings["timestamp_gap_over_100ms"] += 1
                        if (sample.counter - previous.counter) % layout.counter_modulus != 1:
                            warnings["counter_discontinuity"] += 1
                    if layout.original_time is not None and sample.original_timestamp_s is None:
                        warnings["invalid_original_timestamp"] += 1
                    previous = sample
                _validate_extent(layout, rows, valid_rows, first, previous, errors, warnings)
        except DatasetError as error:
            errors[str(error)] += 1
        return Validation(rows, errors, warnings)


def _looks_like_eeg(path: Path) -> bool:
    parts = path.stem.upper().split("_")
    return len(parts) > 1 and (
        parts[1] == "EEG" or parts[1].startswith("EPOC")
        or (len(parts) > 2 and parts[1] == "COGNIFIT" and parts[2].startswith("EPOC"))
    )


def _number(text: str, reason: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise DatasetError(reason) from None
    if not math.isfinite(value):
        raise DatasetError(reason)
    return value


def _optional_number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return math.nan


@dataclass(frozen=True)
class _Layout:
    metadata: EEGMetadata
    time: int
    counter: int
    scalp: tuple[int, ...]
    original_time: int | None
    counter_modulus: int
    declared_start: float | None
    declared_stop: float | None

    def decode(self, row: list[str], *, allow_missing: bool = False) -> EEGSample:
        if len(row) != self.metadata.column_count:
            raise DatasetError("row_width_mismatch")
        timestamp = _number(row[self.time], "invalid_timestamp")
        counter = _number(row[self.counter], "invalid_counter")
        if not counter.is_integer() or not 0 <= counter < self.counter_modulus:
            raise DatasetError("invalid_counter")
        if allow_missing:
            values = tuple(_optional_number(row[i]) for i in self.scalp)
            return EEGSample(timestamp, int(counter), values)
        values = tuple(_number(row[i], "missing_or_invalid_scalp_value") for i in self.scalp)
        original = None
        if self.original_time is not None:
            try:
                original = _number(row[self.original_time], "invalid_original_timestamp")
            except DatasetError:
                pass
        return EEGSample(timestamp, int(counter), values, original)


def _read_layout(device: Device, reader: Iterator[list[str]]) -> _Layout:
    expected_rows = start = stop = original = None
    if device == Device.CGX_QUICK_32R:
        rate, modulus = 500, 128
        channels = CGX_CHANNELS
        scalp = tuple(f"{name}(uV)" for name in channels)
        clock, counter = "timestamps", "Packet Counter"
        origin = "device_relative"
        header = next(reader, [])
    else:
        fields = {}
        for cell in next(reader, []):
            name, separator, value = cell.partition(":")
            if separator:
                field = name.strip().lower()
                if field in fields:
                    raise DatasetError("ambiguous_emotiv_preamble")
                fields[field] = value.strip()
        if "headset type" not in fields:
            raise DatasetError("missing_emotiv_preamble")
        if EPOC_DEVICES.get(fields["headset type"].upper()) != device:
            raise DatasetError("emotiv_model_mismatch")
        try:
            rate_text = fields["sampling rate"]
            if not rate_text.isdecimal():
                eeg_rates = [part.removeprefix("eeg_") for part in rate_text.lower().split(";")
                             if part.startswith("eeg_")]
                if len(eeg_rates) != 1:
                    raise ValueError
                rate_text = eeg_rates[0]
            rate = int(rate_text)
            expected_rows = int(fields["samples"])
            declared_columns = int(fields["channels"])
            start = _number(fields["start timestamp"], "invalid_emotiv_start")
            stop = _number(fields["stop timestamp"], "invalid_emotiv_stop")
        except (KeyError, ValueError):
            raise DatasetError("malformed_emotiv_preamble") from None
        if rate not in (128, 256):
            raise DatasetError("unsupported_sample_rate")
        if expected_rows <= 0 or declared_columns <= 0 or stop < start:
            raise DatasetError("malformed_emotiv_preamble")
        header = next(reader, [])
        if len(header) not in (declared_columns, declared_columns + ("OriginalTimestamp" in header)):
            raise DatasetError("declared_column_count_mismatch")
        modulus, channels = rate, EPOC_CHANNELS
        scalp = tuple(f"EEG.{name}" for name in channels)
        clock, counter = "Timestamp", "EEG.Counter"
        origin = "emotiv_export_epoch"
        if "OriginalTimestamp" in header:
            original = header.index("OriginalTimestamp")
    if len(header) != len(set(header)) or any(name not in header for name in (*scalp, clock, counter)):
        raise DatasetError("invalid_channel_schema")
    observed = {name for name in header if name.startswith("EEG.") and name[4:].isalnum()
                and name[-1:].isdigit()} if device != Device.CGX_QUICK_32R else {
                    name for name in header if name.endswith("(uV)")
                    and name not in {"A2(uV)", "ExG 1(uV)", "ExG 2(uV)"}
                }
    if observed != set(scalp):
        raise DatasetError("unsupported_scalp_montage")
    excluded = {*scalp, clock, counter, "OriginalTimestamp"}
    meta = EEGMetadata(device, rate, channels, tuple(name for name in header if name not in excluded),
                       len(header), expected_rows, origin)
    return _Layout(meta, header.index(clock), header.index(counter),
                   tuple(header.index(name) for name in scalp), original, modulus, start, stop)


def _validate_extent(layout, rows, valid_rows, first, last, errors, warnings):
    if rows == 0:
        errors["empty_eeg"] += 1
    elif valid_rows < 2:
        errors["insufficient_valid_samples"] += 1
    if layout.metadata.expected_rows is not None and layout.metadata.expected_rows != rows:
        errors["declared_sample_count_mismatch"] += 1
    if first is None or last is None or valid_rows < 2:
        return
    span = last.timestamp_s - first.timestamp_s
    if span <= 0:
        errors["nonpositive_duration"] += 1
    elif valid_rows == rows:
        rate = layout.metadata.rate_hz
        if abs((rows - 1) / span - rate) > rate * 0.2:
            warnings["effective_rate_deviation"] += 1
    if layout.declared_start is not None and (
        abs(first.timestamp_s - layout.declared_start) > 1e-5
        or abs(last.timestamp_s - layout.declared_stop) > 1e-5
    ):
        errors["declared_timestamp_mismatch"] += 1
