"""Synthetic unit tests for BALLADEER ingestion."""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from qraftnet.contracts.eeg import Assessment, Device, Recruitment
from qraftnet.ingestion.balladeer import BalladeerDataset, CGX_CHANNELS, DatasetError, EPOC_CHANNELS


class BalladeerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.demographics = self.root / "users_demographics.json"
        self.labels([{"user": "synthetic", "group": 2, "diagnosed": "undetermined"}])
        self.dataset = BalladeerDataset(self.root)

    def labels(self, records):
        self.demographics.write_text(json.dumps(records), encoding="utf-8")

    def create(self, condition, name, rows):
        path = self.root / "synthetic" / condition / "1700000000" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle).writerows(rows)
        return path

    def cgx(self, rows=None, header=None):
        if rows is None:
            rows = [[3.0, 127, *range(29), 0], [3.002, 0, *range(29), 0]]
        if header is None:
            header = ["timestamps", "Packet Counter", *(f"{name}(uV)" for name in CGX_CHANNELS), "A2(uV)"]
        return self.create("SlacklineLvl1", "synthetic_EEG_CGX_test.csv", [header, *rows])

    def epoc(self, rate=256, model="EPOCPLUS", declared=2, width=16, stop=1.00390625):
        columns = ["Timestamp", "OriginalTimestamp", "EEG.Counter", *(f"EEG.{name}" for name in EPOC_CHANNELS)]
        preamble = [f"headset type:{model}", f"sampling rate:{rate}", f"samples:{declared}",
                    f"channels:{width}", "start timestamp:1", f"stop timestamp:{stop}"]
        rows = [[1, 1, 255, *range(14)], [1.00390625, 1.00390625, 0, *range(14)]]
        return self.create("AttentionRobotsDesktop", "synthetic_EEG_EPOCPLUS_device_test.csv",
                           [preamble, columns, *rows])

    def recording(self):
        return self.dataset.inventory().recordings[0]

    def test_cgx_original_channel_order_and_read_only(self):
        path = self.cgx()
        before = path.read_bytes()
        recording = self.recording()
        metadata = self.dataset.metadata(recording)
        self.assertEqual((metadata.device, metadata.rate_hz, metadata.time_origin),
                         (Device.CGX_QUICK_32R, 500, "device_relative"))
        self.assertEqual(metadata.scalp_channels, CGX_CHANNELS)
        self.assertEqual(metadata.auxiliary_columns, ("A2(uV)",))
        self.assertEqual(tuple(self.dataset.samples(recording))[0].scalp_uv, tuple(range(29)))
        self.assertTrue(self.dataset.validate(recording).valid)
        self.assertEqual(path.read_bytes(), before)

    def test_labels_distinguish_recruitment_and_assessment(self):
        self.cgx()
        for assessment in Assessment:
            with self.subTest(assessment=assessment):
                self.labels([{"user": "synthetic", "group": 2, "diagnosed": assessment.value}])
                participant = self.recording().participant
                self.assertEqual(participant.recruitment, Recruitment.COMPARISON)
                self.assertEqual(participant.assessment, assessment)
                self.assertNotIn("synthetic", repr(self.recording()))

    def test_emotiv_preamble_original_clock_and_256_wrap(self):
        self.epoc()
        recording = self.recording()
        metadata = self.dataset.metadata(recording)
        self.assertEqual((metadata.device, metadata.rate_hz, metadata.expected_rows),
                         (Device.EPOC_PLUS, 256, 2))
        self.assertEqual(metadata.scalp_channels, EPOC_CHANNELS)
        self.assertEqual(next(self.dataset.samples(recording)).original_timestamp_s, 1)
        result = self.dataset.validate(recording)
        self.assertTrue(result.valid)
        self.assertFalse(result.warnings)

    def test_multistream_rate_and_alternate_cognifit_filename(self):
        path = self.epoc(rate="eeg_256;mot_64;pm_0.1;pow_8", model="EPOCX")
        self.create("Cognifit", "synthetic_Cognifit_EPOCX_device_test.csv",
                    list(csv.reader(path.read_text(encoding="utf-8").splitlines())))
        inventory = self.dataset.inventory()
        recording = next(r for r in inventory.recordings if r.condition == "Cognifit")
        self.assertEqual(self.dataset.metadata(recording).rate_hz, 256)
        self.assertTrue(self.dataset.validate(recording).valid)

    def test_missing_timing_and_bad_rows_are_counted(self):
        self.cgx([[3.0, 127, *range(29), 0], [2.0, 0, *range(29), 0],
                  [4.0, 1, "nan", *range(28), 0], [4.01, 2], ["", 3, *range(29), 0]])
        result = self.dataset.validate(self.recording())
        self.assertFalse(result.valid)
        self.assertEqual(result.rows, 5)
        for reason in ("backward_timestamp", "missing_or_invalid_scalp_value", "row_width_mismatch", "invalid_timestamp"):
            self.assertEqual(result.errors[reason], 1)

    def test_gap_and_counter_warnings_preserve_readable_data(self):
        self.cgx([[3.0, 10, *range(29), 0], [3.2, 115, *range(29), 0]])
        result = self.dataset.validate(self.recording())
        self.assertTrue(result.valid)
        self.assertEqual(result.warnings["timestamp_gap_over_100ms"], 1)
        self.assertEqual(result.warnings["counter_discontinuity"], 1)

    def test_emotiv_declared_extent_mismatch(self):
        self.epoc(declared=3, stop=1.01)
        result = self.dataset.validate(self.recording())
        self.assertEqual(result.errors["declared_sample_count_mismatch"], 1)
        self.assertEqual(result.errors["declared_timestamp_mismatch"], 1)

    def test_bad_device_metadata_reports_reason(self):
        for kwargs, reason in (({"rate": 64}, "unsupported_sample_rate"),
                               ({"model": "EPOCX"}, "emotiv_model_mismatch"),
                               ({"width": 4}, "declared_column_count_mismatch")):
            with self.subTest(reason=reason):
                self.epoc(**kwargs)
                self.assertEqual(self.dataset.validate(self.recording()).errors[reason], 1)

    def test_missing_and_duplicate_recordings_are_visible(self):
        path = self.cgx()
        (path.parent / "synthetic_EEG_CGX_duplicate.csv").write_bytes(path.read_bytes())
        inventory = self.dataset.inventory()
        self.assertFalse(inventory.recordings)
        self.assertEqual(inventory.exclusions["SlacklineLvl1", "ambiguous_eeg"], 1)
        self.assertEqual(inventory.exclusions["Cognifit", "missing_condition"], 1)

    def test_file_removed_after_inventory(self):
        path = self.cgx()
        recording = self.recording()
        path.unlink()
        self.assertEqual(self.dataset.validate(recording).errors["missing_eeg"], 1)

    def test_unreadable_csv_and_missing_channels(self):
        path = self.cgx(header=["invalid"])
        self.assertEqual(self.dataset.validate(self.recording()).errors["invalid_channel_schema"], 1)
        path.write_text('"unterminated', encoding="utf-8")
        self.assertEqual(self.dataset.validate(self.recording()).errors["unreadable_eeg"], 1)

    def test_invalid_or_duplicate_demographics(self):
        self.labels([{"user": "synthetic", "group": 2, "diagnosed": "maybe"}])
        with self.assertRaisesRegex(DatasetError, "^invalid_participant_metadata$"):
            self.dataset.inventory()
        self.labels([{"user": "synthetic", "group": 1, "diagnosed": "yes"}] * 2)
        with self.assertRaisesRegex(DatasetError, "^duplicate_participant_metadata$"):
            self.dataset.inventory()

    def test_quality_stream_keeps_missing_cells_and_recovers_after_bad_rows(self):
        self.cgx([[3.0, 127, "", *range(28), 0], [3.002, 0],
                  [3.004, 1, *range(29), 0]])
        recording = self.recording()
        first, malformed, last = self.dataset.quality_samples(recording)
        self.assertTrue(math.isnan(first.scalp_uv[0]))
        self.assertIsNone(malformed)
        self.assertEqual(last.counter, 1)
        with self.assertRaisesRegex(DatasetError, "^missing_or_invalid_scalp_value$"):
            list(self.dataset.samples(recording))

    def test_cli_outputs_aggregates_without_identifiers(self):
        self.cgx()
        script = Path(__file__).resolve().parents[1] / "scripts" / "validate_balladeer_eeg.py"
        result = subprocess.run([sys.executable, "-B", str(script), str(self.root), "--representative"],
                                capture_output=True, text=True, check=True)
        self.assertNotIn("synthetic", result.stdout)
        self.assertNotIn("1700000000", result.stdout)
        self.assertNotIn(str(self.root), result.stdout)
        self.assertEqual(json.loads(result.stdout)["validated_recordings"], 1)

    def test_unknown_device_and_invalid_root(self):
        self.create("Cognifit", "synthetic_EEG_UNKNOWN_test.csv", [["unrecognized"]])
        self.assertEqual(self.dataset.inventory().exclusions["Cognifit", "unsupported_device_condition"], 1)
        with self.assertRaisesRegex(DatasetError, "^missing_dataset_directory$"):
            BalladeerDataset(self.root / "missing")
