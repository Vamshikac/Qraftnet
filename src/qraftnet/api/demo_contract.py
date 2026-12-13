"""Allowlisted archive projection for the documented integration demo export."""
import math
from uuid import UUID

from qraftnet.eeg.features import FEATURES

SOURCE_SCHEMA = "qraftnet-demo-session-v1"
ARCHIVE_SCHEMA = "qraftnet-demo-archive-v1"
STATUSES = ("completed", "interrupted", "incomplete")
ANCHORS = ("session_start", "session_end", "round_prepare", "round_start",
           "timeout", "interruption", "pause", "resume")
COUNTS = ("planned_missions", "completed_missions", "planned_rounds", "completed_rounds",
          "interrupted_rounds", "incomplete_rounds", "not_started_rounds", "planned_ms", "scored_ms")
GAME_METRICS = ("targets", "distractors", "hits", "omissions", "commissions", "correct_rejections",
                "hit_rate", "omission_rate", "commission_rate", "selection_precision",
                "distinct_cells", "selections", "deselections", "interaction_rate")
TIMING_METRICS = ("count", "mean_ms", "median_ms", "iqr_ms", "sample_sd_ms")


def session_id(value):
    if not isinstance(value, str):
        raise ValueError("invalid_session_id")
    parsed = UUID(value)
    if parsed.version != 4 or str(parsed) != value:
        raise ValueError("invalid_session_id")
    return value


def choice(value, options):
    if value not in options:
        raise ValueError("invalid_enum")
    return value


def number(value, low=-1e12, high=1e12):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError("invalid_number")
    return value


def integer(value):
    if type(value) is not int:
        raise ValueError("invalid_count")
    return number(value, 0)


def fields(obj, names, validate):
    if not isinstance(obj, dict):
        raise ValueError("invalid_object")
    return {name: validate(obj[name]) for name in names if name in obj}


def game_projection(modality, identity, status):
    data = modality["features"]
    if (data["session_id"] != identity or data["feature_schema"] != "astro-rescue-behavior-1"
            or data["purpose"] != "synthetic_demo"
            or data["session"]["status"] != status or modality["source"] != "astro_rescue"):
        raise ValueError("incompatible_game")
    session = data["session"]
    counts = fields(session, COUNTS, integer)
    if counts.keys() != set(COUNTS) or sum(counts[key] for key in COUNTS[3:7]) != counts["planned_rounds"]:
        raise ValueError("invalid_game_rounds")
    metrics = session["metrics"]
    if bool(counts["completed_rounds"]) != (metrics is not None):
        raise ValueError("invalid_game_metrics")
    projected = None
    if metrics is not None:
        projected = fields(metrics, GAME_METRICS, lambda x: None if x is None else number(x, 0))
        for key in ("first_target_selection", "first_interaction"):
            projected[key] = fields(metrics[key], TIMING_METRICS, lambda x: None if x is None else number(x, 0))
    return {"source": "astro_rescue", "protocol": choice(data["protocol"], ("astro-rescue-0.2", "astro-rescue-0.3")),
            "availability": "available" if counts["completed_rounds"] else "unavailable",
            "session": counts | {"metrics": projected},
            "model_status": "withheld_incompatible_balladeer_features"}


def eeg_projection(modality, identity):
    if modality["source"] != "synthetic":
        raise ValueError("unsupported_live_eeg_source")
    state = modality["state"]
    if state is None:
        return {"origin": "synthetic_digital_twin", "availability": "unavailable", "state": None}
    source, run = state["source"], state["session"]
    if source["kind"] != "synthetic" or run["id"] != identity:
        raise ValueError("incompatible_eeg_session")
    channels = source["channel_names"]
    if not isinstance(channels, list) or not 1 <= len(channels) <= 16 or len(set(channels)) != len(channels):
        raise ValueError("invalid_demo_channels")
    # Only simulator labels are stored. Custom labels could contain private text.
    channels = [choice(channel, tuple(f"SIM-{i}" for i in range(1, 17))) for channel in channels]
    counts = fields(run, ("scheduled_samples", "delivered_samples", "missing_samples"), integer)
    if counts["delivered_samples"] + counts["missing_samples"] != counts["scheduled_samples"]:
        raise ValueError("invalid_eeg_counts")
    quality = state["quality"]
    features = state["features"]
    matrix = None
    provisional = run["status"] == "running"
    if quality is not None:
        original_quality = quality
        quality = fields(quality, ("analyzed_samples", "usable_samples", "valid_windows", "rejected_windows"), integer) | {
            "usable_fraction": None if quality["usable_fraction"] is None else number(quality["usable_fraction"], 0, 1)}
        quality["provisional"] = provisional or original_quality.get("provisional") is True
        if quality["usable_samples"] > quality["analyzed_samples"] or quality["analyzed_samples"] > counts["delivered_samples"]:
            raise ValueError("invalid_quality_counts")
    if features is not None and not isinstance(features, dict):
        raise ValueError("invalid_eeg_features")
    if features is not None and not provisional and features.get("recording_summary") is not None:
        if features["names"] != list(FEATURES) or features["channels"] != channels:
            raise ValueError("invalid_feature_layout")
        values = features["recording_summary"]
        matrix = {}
        for key, validator in (("median", lambda x: None if x is None else number(x)), ("valid_window_counts", integer)):
            rows = values[key]
            if len(rows) != len(channels) or any(len(row) != len(FEATURES) for row in rows):
                raise ValueError("invalid_feature_shape")
            matrix[key] = [[validator(cell) for cell in row] for row in rows]
    return {"origin": "synthetic_digital_twin", "availability": "available" if counts["delivered_samples"] else "unavailable",
            "state": {"status": choice(run["status"], ("running", "stopped", "completed")),
                      "rate_hz": choice(integer(source["rate_hz"]), (128, 256, 500)),
                      "channels": channels, "units": choice(source["units"], ("uV",)),
                      "playback_elapsed_s": number(run["playback_elapsed_s"], 0),
                      "provisional": provisional, **counts, "quality": quality, "features": matrix,
                      "feature_names": FEATURES if matrix is not None else None}}


def timing_projection(timing):
    clock = timing["game_clock"]
    if (clock["domain"], clock["unit"]) != ("browser-performance", "ms"):
        raise ValueError("unknown_clock")
    status = choice(timing["status"], ("unavailable", "inconsistent_clock_probes", "estimated_software_clock_mapping"))
    anchors = timing["game_anchors"]
    if not isinstance(anchors, list) or len(anchors) > 256:
        raise ValueError("invalid_anchors")
    saved, last_seq, last_time = [], 0, 0
    origin = number(clock["originMs"], 0)
    for anchor in anchors:
        sequence = integer(anchor["eventSeq"])
        relative = number(anchor["tMs"], 0)
        browser = number(anchor["browserMs"], 0)
        if sequence <= last_seq or relative < last_time or abs(browser - origin - relative) > 1e-4:
            raise ValueError("invalid_clock_anchor")
        last_seq, last_time = sequence, relative
        saved.append({"event_seq": sequence, "event_type": choice(anchor["eventType"], ANCHORS),
                      "relative_ms": relative, "browser_ms": browser,
                      **(fields(anchor, ("estimated_acquisition_s",), number)
                         if status == "estimated_software_clock_mapping" else {})})
    mapping = fields(timing, ("probe_count", "round_trip_ms", "half_round_trip_ms",
                              "observed_offset_spread_ms", "acquisition_started_s",
                              "acquisition_scheduled_end_s"), lambda x: number(x, 0))
    if status == "estimated_software_clock_mapping":
        mapping["clock_domain"] = "simulator_monotonic_seconds"
        mapping["clock_id"] = session_id(timing["clock_id"])
        mapping["browser_to_simulator_offset_s"] = number(timing["browser_to_simulator_offset_s"])
    return {"status": status, "clock_domain": "browser-performance", "origin_ms": origin,
            "anchors": saved, "software_mapping": mapping}


def project(body, identity):
    if (body["schema"] != SOURCE_SCHEMA or body["purpose"] != "local_integration_demo"
            or session_id(body["session_id"]) != identity or body["prediction"]["available"] is not False):
        raise ValueError("unsupported_demo")
    status = choice(body["status"], STATUSES)
    modalities = body["modalities"]
    return {"schema": ARCHIVE_SCHEMA, "source_schema": SOURCE_SCHEMA, "purpose": "local_integration_demo",
            "session_id": identity, "status": status, "timing": timing_projection(body["timing"]),
            "modalities": {"behaviour": game_projection(modalities["behaviour"], identity, status),
                           "eeg": eeg_projection(modalities["eeg"], identity),
                           "webcam": {"availability": choice(modalities["webcam"]["availability"],
                                                             ("available", "unavailable")),
                                      "observations_retained": False}},
            "temporal_assessment": {"available": False, "reason": "no_validated_temporal_endpoint"},
            "fusion": {"available": False, "reason": "demo_sources_not_validated_for_fusion"},
            "prediction": {"available": False, "reason": "live_demo_outside_retrospective_model_domain"}}
