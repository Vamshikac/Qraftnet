"""Project a finalized demo summary onto the fields allowed in local reports."""

import re


REPORT_SCHEMA = "qraftnet-demo-report-v1"
SESSION_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
MISSION_IDS = ("lumen", "aqua", "ember", "nebula")
EEG_REASONS = {
    None, "simulator_disabled_for_demo", "simulator_busy", "simulator_start_unavailable",
    "simulator_finalization_unavailable", "no_simulated_samples", "no_matching_simulator_session",
    "start_anchor_not_observed",
}
WEBCAM_FIELDS = {
    "sampled_frames": ("frames", 1_000_000),
    "usable_pose_frames": ("frames", 1_000_000),
    "usable_pose_fraction": ("fraction", 1),
    "mean_adjacent_head_step": ("degrees", 180),
    "near_reference_fraction": ("fraction", 1),
    "reference_compared_frames": ("frames", 1_000_000),
    "face_count_last_checked_frame": ("faces", 2),
    **{f"latest_head_{axis}": ("degrees", 180) for axis in ("yaw", "pitch", "roll")},
    **{f"{reason}_frames": ("frames", 1_000_000)
       for reason in ("low_resolution", "dark_frame", "bright_frame", "low_contrast")},
}
LIMITATIONS = [
    "Local demonstration. Historical BALLADEER EEG belongs to a separate archived session.",
    "Webcam observations describe sampled framing and movement. Gaze and attention are outside scope.",
    "Clock estimates describe software timing. External synchronization and physical latency remain unverified.",
    "Clinical validity and equivalence with historical BALLADEER sessions remain unverified.",
]


def valid_session_id(value):
    return isinstance(value, str) and SESSION_ID.fullmatch(value) is not None


def object_field(value):
    if not isinstance(value, dict):
        raise ValueError("expected_object")
    return value


def number(value, limit, *, count=False):
    allowed = (int,) if count else (int, float)
    if type(value) not in allowed or not 0 <= value <= limit:
        raise ValueError("invalid_measurement")
    return value


def _game(observation, session_id, status):
    game = object_field(observation["features"])
    session = object_field(game["session"])
    if (observation["source"] != "astro_rescue" or game["purpose"] != "synthetic_demo"
            or game["feature_schema"] != "astro-rescue-behavior-1" or game["session_id"] != session_id
            or session["status"] != status or game["protocol"] not in ("astro-rescue-0.2", "astro-rescue-0.3")):
        raise ValueError("unsupported_game_observation")
    rounds = number(session["completed_rounds"], 12, count=True)
    if (session["planned_rounds"] != 12 or session["scored_ms"] != rounds * 20_000
            or (rounds == 12) != (status == "completed")
            or observation["availability"] != ("available" if rounds else "unavailable")):
        raise ValueError("inconsistent_game_observation")
    metrics = None
    if rounds:
        source = object_field(session["metrics"])
        metrics = {name: number(source[name], rounds * limit, count=True)
                   for name, limit in (("hits", 6), ("omissions", 6), ("commissions", 18))}
        if metrics["hits"] + metrics["omissions"] != rounds * 6:
            raise ValueError("inconsistent_target_counts")
        metrics["interaction_rate"] = number(source["interaction_rate"], 72)
    elif session["metrics"] is not None:
        raise ValueError("unexpected_game_outcomes")
    report = {"source": "astro_rescue", "protocol": game["protocol"], "availability": observation["availability"],
              "planned_rounds": 12, "completed_rounds": rounds, "scored_seconds": rounds * 20, "metrics": metrics}
    if "missions" in game:
        report["round_results"] = _game_round_results(game["missions"], rounds, metrics)
    return report


def _game_round_results(missions, completed_count, totals):
    if not isinstance(missions, list) or len(missions) != len(MISSION_IDS):
        raise ValueError("invalid_game_missions")
    results = []
    for mission_id, mission in zip(MISSION_IDS, missions):
        mission = object_field(mission)
        rounds = mission["rounds"]
        if mission["block_id"] != mission_id or not isinstance(rounds, list) or len(rounds) != 3:
            raise ValueError("invalid_game_mission")
        for index, raw in enumerate(rounds, 1):
            raw = object_field(raw)
            round_id = f"{mission_id}-{index}"
            status = raw["status"]
            if raw["round_id"] != round_id or status not in ("completed", "interrupted", "incomplete", "not_started"):
                raise ValueError("invalid_game_round")
            complete = status == "completed"
            if raw["scored_ms"] != (20_000 if complete else 0):
                raise ValueError("invalid_game_round_duration")
            counts = None
            if complete:
                source = object_field(raw["metrics"])
                counts = {name: number(source[name], limit, count=True)
                          for name, limit in (("hits", 6), ("omissions", 6), ("commissions", 18))}
                if counts["hits"] + counts["omissions"] != 6:
                    raise ValueError("inconsistent_round_targets")
            elif raw["metrics"] is not None:
                raise ValueError("unexpected_round_outcomes")
            results.append({"round_id": round_id, "status": status, "metrics": counts})
    scored = [row["metrics"] for row in results if row["metrics"] is not None]
    if len(scored) != completed_count or (totals and any(sum(row[key] for row in scored) != totals[key]
                                                        for key in ("hits", "omissions", "commissions"))):
        raise ValueError("inconsistent_game_round_totals")
    return results


def _eeg(observation, session_id):
    state = observation["state"]
    reason = observation.get("reason")
    availability = observation["availability"]
    if observation["source"] != "synthetic" or availability not in ("available", "unavailable") or reason not in EEG_REASONS:
        raise ValueError("unsupported_eeg_observation")
    report = {"source": "synthetic", "availability": availability, "reason": reason, "quality": None}
    if state is None:
        if availability != "unavailable":
            raise ValueError("missing_eeg_state")
        return report
    state = object_field(state)
    source, session = object_field(state["source"]), object_field(state["session"])
    if source["kind"] != "synthetic" or session["id"] != session_id:
        raise ValueError("eeg_provenance_mismatch")
    return _eeg_state(report, state, state["feature_available"])


def _eeg_state(report, state, feature_available):
    source, session = state["source"], state["session"]
    delivered = number(session["delivered_samples"], 61_440, count=True)
    if (delivered > 0) != (report["availability"] == "available") or type(feature_available) is not bool:
        raise ValueError("inconsistent_eeg_observation")
    report.update(sample_rate_hz=number(source["rate_hz"], 512, count=True),
                  delivered_samples=delivered, feature_available=feature_available,
                  feature_summary=_feature_summary(state.get("features")))
    if state["quality"] is not None:
        quality = object_field(state["quality"])
        if type(quality["provisional"]) is not bool:
            raise ValueError("invalid_eeg_quality")
        fraction = quality["usable_fraction"]
        report["quality"] = {
            "provisional": quality["provisional"],
            "usable_fraction": None if fraction is None else number(fraction, 1),
            "valid_windows": number(quality["valid_windows"], 61_440, count=True),
            "rejected_windows": number(quality["rejected_windows"], 61_440, count=True),
        }
    return report


def _feature_summary(features):
    if not isinstance(features, dict) or not isinstance(features.get("latest_valid_window"), dict):
        return None
    names = features["names"]
    window = features["latest_valid_window"]
    if not isinstance(names, (list, tuple)) or "spectral_entropy" not in names or len(names) > 32:
        raise ValueError("unsupported_eeg_features")
    values = window["values"]
    if not isinstance(values, list) or not 0 < len(values) <= 32:
        raise ValueError("unsupported_eeg_channels")
    means = {}
    entropy_channels = 0
    for name in ("spectral_entropy", "theta_relative_power", "alpha_relative_power", "beta_relative_power"):
        if name not in names:
            continue
        index = names.index(name)
        usable = [number(row[index], 1) for row in values if row[index] is not None]
        means[f"mean_latest_window_{name}"] = sum(usable) / len(usable) if usable else None
        if name == "spectral_entropy":
            entropy_channels = len(usable)
    return {
        "configured_features_per_channel": len(names),
        "channels_with_entropy": entropy_channels,
        **means,
        "recording_summary_available": features.get("recording_summary") is not None,
    }


def _historical_eeg(state, playback_id):
    if not state or state["source"]["kind"] != "balladeer_lossless_replay" or state["session"]["id"] != playback_id:
        return None
    report = {
        "source": "balladeer_lossless_replay",
        "availability": "available" if state["session"]["delivered_samples"] else "unavailable",
        "quality": None,
    }
    _eeg_state(report, state, state["availability"]["features"])
    return {**report, "playback_id": playback_id,
            "recording_label": state["source"]["recording_label"], "playback_status": state["session"]["status"],
            "relationship_to_game": "separate_historical_session"}


def _scored_webcam_scope(source, calibrated, max_time):
    source = object_field(source)
    sampled = number(source["sampled_frames"], 1_000_000, count=True)
    tracked = number(source["tracked_frames"], sampled, count=True)
    failed = number(source["failed_image_frames"], sampled - tracked, count=True)
    oriented = number(source["orientation_frames"], tracked if calibrated else 0, count=True)
    orientation = source["orientation"]
    if oriented:
        orientation = object_field(orientation)
        orientation = {axis: {name: _signed_angle(orientation[axis][name])
                              for name in ("mean", "min", "max", "latest")}
                       for axis in ("yaw", "pitch", "roll")}
        if any(not values["min"] - 1e-9 <= values["mean"] <= values["max"] + 1e-9
               or not values["min"] <= values["latest"] <= values["max"] for values in orientation.values()):
            raise ValueError("inconsistent_orientation_range")
    elif orientation is not None:
        raise ValueError("orientation_without_samples")
    observed, moves = source["movement_observed_s"], source["movement_events"]
    near, away = source["near_neutral_s"], source["away_from_neutral_s"]
    if (near is None) != (away is None) or (observed is None) != (moves is None):
        raise ValueError("incomplete_webcam_timing")
    if observed is not None:
        number(observed, max_time)
        number(moves, max(0, tracked - 1), count=True)
        if not observed > 0 or tracked < 2:
            raise ValueError("missing_webcam_movement_support")
    if near is not None:
        number(near, max_time)
        number(away, max_time)
        if not calibrated or observed is None or not 0 < near + away <= observed + .001:
            raise ValueError("missing_webcam_neutral_support")
    reason = (None if oriented else "no_scored_samples" if not sampled else "neutral_reference_unset"
              if not calibrated else "no_usable_pose" if not tracked else "orientation_unavailable")
    return {
        "sampled_frames": sampled, "tracked_frames": tracked, "failed_image_frames": failed,
        "tracking_coverage": tracked / sampled if sampled else None, "orientation_frames": oriented,
        "orientation": orientation, "orientation_unavailable_reason": reason,
        "near_neutral_s": near, "away_from_neutral_s": away, "movement_observed_s": observed,
        "movement_events": moves, "movements_per_minute": moves * 60 / observed if observed else None,
    }


def _signed_angle(value):
    if type(value) not in (int, float):
        raise ValueError("invalid_angle")
    number(abs(value), 180)
    return value


def _scored_webcam(scored, anchors):
    scored = object_field(scored)
    calibration = scored["calibration"]
    if scored["schema"] != "qraftnet-scored-webcam-v1" or calibration not in ("ready", "neutral_reference_unset"):
        raise ValueError("invalid_scored_webcam_schema")
    rounds = scored["rounds"]
    if not isinstance(rounds, list) or len(rounds) > 12:
        raise ValueError("invalid_webcam_rounds")
    markers = [object_field(anchor) for anchor in anchors]
    opened = [anchor["roundId"] for anchor in markers if anchor.get("eventType") == "round_start"]
    if (any(not isinstance(key, str) or re.fullmatch(r"(lumen|aqua|ember|nebula)-[1-3]", key) is None for key in opened)
            or [object_field(row)["round_id"] for row in rounds] != opened or len(opened) != len(set(opened))):
        raise ValueError("webcam_rounds_do_not_match_game")
    calibrated = calibration == "ready"
    completed = {key for key in opened if any(anchor.get("eventType") == "timeout" and anchor.get("roundId") == key
                                               for anchor in markers)}
    projected = [{"round_id": row["round_id"], "game_status": "completed" if row["round_id"] in completed else "interrupted",
                  **_scored_webcam_scope(row, calibrated, 20)}
                 for row in rounds]
    session = _scored_webcam_scope(scored["session"], calibrated, 240)
    for name in ("sampled_frames", "tracked_frames", "failed_image_frames", "orientation_frames",
                 "near_neutral_s", "away_from_neutral_s", "movement_observed_s", "movement_events"):
        if abs((session[name] or 0) - sum(row[name] or 0 for row in projected)) > .001:
            raise ValueError("webcam_session_does_not_match_rounds")
    return {"schema": scored["schema"], "calibration": calibration, "session": session, "rounds": projected}


def _webcam(observation, anchors):
    availability = observation["availability"]
    if availability not in ("available", "unavailable") or observation["compatibility"] != "not_evaluated":
        raise ValueError("unsupported_webcam_observation")
    if availability == "unavailable":
        reason = observation.get("reason")
        if reason not in ("webcam_adapter_unavailable", "no_webcam_measurements"):
            raise ValueError("invalid_webcam_reason")
        return {"availability": availability, "reason": reason, "metrics": {}}
    metrics = observation["metrics"]
    scored = observation.get("scored")
    if (observation["schema"] != "qraftnet-webcam-summary-v1" or not isinstance(metrics, list)
            or len(metrics) > 32 or (not metrics and scored is None)):
        raise ValueError("invalid_webcam_metrics")
    selected = {}
    for metric in metrics:
        metric = object_field(metric)
        field = WEBCAM_FIELDS.get(metric["name"])
        if field is None:
            continue
        unit, limit = field
        if metric["unit"] != unit or metric["name"] in selected:
            raise ValueError("invalid_webcam_metrics")
        value = metric["value"]
        if metric["name"].startswith("latest_head_") and type(value) in (int, float):
            number(abs(value), limit)
            selected[metric["name"]] = value
        else:
            selected[metric["name"]] = number(value, limit, count=unit in ("frames", "faces"))
    result = {"availability": "available" if selected else "unavailable",
              "reason": None if selected else "no_webcam_measurements", "metrics": selected}
    if scored is not None:
        result["scored"] = _scored_webcam(scored, anchors)
    return result


def build_report(value, archive_state=None):
    value = object_field(value)
    session_id, status = value["session_id"], value["status"]
    if (not valid_session_id(session_id) or status not in ("completed", "incomplete")
            or value["schema"] != "qraftnet-demo-session-v1" or value["purpose"] != "local_integration_demo"
            or value["prediction"] != {"available": False, "reason": "live_demo_outside_retrospective_model_domain"}):
        raise ValueError("unsupported_demo_session")
    modalities = object_field(value["modalities"])
    timing = object_field(value["timing"])
    clock_status = timing["status"]
    anchors = timing["game_anchors"]
    if (clock_status not in ("estimated_software_clock_mapping", "inconsistent_clock_probes", "unavailable")
            or not isinstance(anchors, list) or len(anchors) > 4096):
        raise ValueError("unsupported_timing_summary")
    selected_source = value.get("selected_eeg_source", "synthetic")
    playback_id = value.get("historical_playback_id")
    if selected_source not in ("synthetic", "archive", "none") or (
        playback_id is not None and (selected_source != "archive" or not valid_session_id(playback_id))
    ):
        raise ValueError("unsupported_eeg_selection")
    eeg = _eeg(object_field(modalities["eeg"]), session_id)
    if selected_source != "synthetic" and eeg["availability"] != "unavailable":
        raise ValueError("unexpected_live_eeg")
    return {
        "schema": REPORT_SCHEMA, "source_schema": value["schema"], "session_id": session_id, "status": status,
        "gameplay": _game(object_field(modalities["behaviour"]), session_id, status),
        "selected_eeg_source": selected_source, "eeg": eeg,
        "historical_eeg": _historical_eeg(archive_state, playback_id) if playback_id else None,
        "webcam": _webcam(object_field(modalities["webcam"]), anchors),
        "timing": {"status": clock_status, "anchor_count": len(anchors),
                   "round_trip_ms": (number(timing["round_trip_ms"], 60_000)
                                     if clock_status == "estimated_software_clock_mapping" else None)},
        "prediction_available": False, "limitations": LIMITATIONS.copy(),
    }
