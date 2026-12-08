"""Read BALLADEER locally and emit aggregate QC only. Python 3.12 standard library."""
import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import sys
from statistics import median


CGX = "AF7 Fpz F7 Fz T7 FC6 Fp1 F4 C4 Oz CP6 Cz PO8 CP5 O2 O1 P3 P4 P7 P8 Pz PO7 T8 C3 Fp2 F3 F8 FC5 AF8".split()
EPOC = "AF3 F7 F3 FC5 T7 P7 O1 O2 P8 T8 FC6 F4 F8 AF4".split()
TASKS = ("AttentionRobotsDesktop", "Cognifit", "SlacklineLvl1", "SlacklineLvl6", "SlacklineLvl11")
KINDS = ("EEG_CGX", "EPOC", "GAME_DATA", "TAGS", "EYE_TRACKING_DATA")
BLOCK_SPLITS = tuple((0, *split, 14) for split in combinations(range(1, 14), 3))


def measurement(text):
    try:
        return float(text)
    except ValueError:
        return math.nan


def eeg(path, kind):
    """Audit every EEG sample. Return only file summaries to the parent process."""
    em = kind == "EPOC"
    out = Counter()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        if em:
            preamble = ",".join(next(reader, ()))
            rate = re.search(r"sampling rate:[^0-9]*([0-9]+)", preamble, re.I)
            out["rate"] = int(rate[1]) if rate else 0
            expected = [f"EEG.{name}" for name in EPOC]
            clock, counter = "Timestamp", "EEG.Counter"
        else:
            out["rate"] = 500
            expected = [f"{name}(uV)" for name in CGX]
            clock, counter = "timestamps", "Packet Counter"
        header = next(reader, ())
        if any(field not in header for field in [*expected, clock, counter]):
            out["bad_schema"] = 1
            return out
        indices = [header.index(field) for field in expected]
        start, end = min(indices), max(indices) + 1
        contiguous = indices == list(range(start, end))
        ti, ci = header.index(clock), header.index(counter)
        ii = header.index("EEG.Interpolated") if "EEG.Interpolated" in header else None
        tri = header.index("TRIGGER") if "TRIGGER" in header else None
        rate_hz = out["rate"]
        counter_modulus = rate_hz if em else 128
        channel_count = len(expected)
        lows, highs = [math.inf] * channel_count, [-math.inf] * channel_count
        previous = [math.nan] * channel_count
        run, flat_channels = [0] * channel_count, set()
        last_t = last_c = first_t = None
        width = len(header)
        for row in reader:
            out["rows"] += 1
            if len(row) != width:
                out["bad_width"] += 1
                if len(row) < max(end, ti + 1, ci + 1):
                    continue
            t, c = measurement(row[ti]), measurement(row[ci])
            if math.isfinite(t):
                if first_t is None:
                    first_t = t
                if last_t is not None:
                    dt = t - last_t
                    if dt <= 0:
                        out["duplicate_time" if dt == 0 else "backward_time"] += 1
                    if dt > 0.1:
                        out["time_gap_gt_100ms"] += 1
                last_t = t
            else:
                out["invalid_time"] += 1
            if math.isfinite(c) and c.is_integer() and 0 <= c < counter_modulus:
                if last_c is not None and (c - last_c) % counter_modulus != 1:
                    out["counter_steps"] += 1
                last_c = c
            else:
                out["invalid_counter"] += 1
                last_c = None
            if ii is not None and len(row) > ii and row[ii] in {"1", "1.0", "True", "true"}:
                out["vendor_interpolated_rows"] += 1
            if tri is not None and len(row) > tri:
                marker = measurement(row[tri])
                if math.isfinite(marker) and marker != 0:
                    out["nonzero_trigger_rows"] += 1
            fields = row[start:end] if contiguous else [row[i] for i in indices]
            for i, value in enumerate(map(measurement, fields)):
                if not math.isfinite(value):
                    out["nonfinite_scalp_values"] += 1
                    previous[i], run[i] = math.nan, 0
                    continue
                if value < lows[i]:
                    lows[i] = value
                if value > highs[i]:
                    highs[i] = value
                if abs(value - previous[i]) >= 500:
                    out["steps_ge_500uv"] += 1
                run[i] = run[i] + 1 if value == previous[i] else 1
                if run[i] >= rate_hz > 0:
                    flat_channels.add(i)
                previous[i] = value
        out["flat_channels_ge_1s"] = len(flat_channels)
        out["constant_channels"] = sum(low == high for low, high in zip(lows, highs))
        out["range_ge_1000uv_channels"] = sum(
            math.isfinite(low) and math.isfinite(high) and high - low >= 1000
            for low, high in zip(lows, highs)
        )
        if first_t is not None and last_t > first_t:
            out["span"] = last_t - first_t
            out["start"], out["stop"] = first_t, last_t
    return out


def eeg_job(job):
    path, kind = job
    try:
        return eeg(path, kind)
    except (OSError, UnicodeError, csv.Error):
        return Counter(read_error=1)


def behavioral(path, kind, schedule=()):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
    if kind == "GAME_DATA":
        if len(rows) != 1:
            return {"valid": False}
        row = rows[0]
        try:
            ws = [float(row[f"velocidadTrabajoBloque{i}"]) for i in range(1, 5)]
            omissions, commissions = (
                [int(row[f"{key}{i}"]) for i in range(1, 5)]
                for key in ("omisionBloque", "comisionBloque")
            )
            max_bots = json.loads(row["maxBots"])
            hits = [int(row[f"aciertosBloque{i}"]) for i in range(1, 5)] if "aciertosBloque1" in row else None
        except (KeyError, ValueError, TypeError):
            return {"valid": False}
        if not isinstance(max_bots, list) or len(max_bots) != 14 or not all(
            type(x) is int and 0 <= x <= 47 for x in max_bots
        ):
            return {"valid": False}
        matches = False
        for split in BLOCK_SPLITS:
            means = [sum(max_bots[a:b]) / (b - a) for a, b in zip(split, split[1:])]
            if any(all(abs(actual - mean - shift) < 0.001 for actual, mean in zip(ws, means))
                   for shift in (-1, 0, 1)):
                matches = True
                break
        return {
            "valid": all(math.isfinite(x) and x >= 0 for x in ws + omissions + commissions + (hits or [])),
            "matches_any_contiguous_block_mean": matches,
            "has_hits": hits is not None,
            "ws_equals_sum_maxbots": sum(ws) == sum(max_bots),
            "ws_equals_sum_maxbots_plus_14": sum(ws) == sum(max_bots) + 14,
            "ws_equals_sum_maxbots_plus_nonzero": sum(ws) == sum(max_bots) + sum(x > 0 for x in max_bots),
            "ws_equals_sum_maxbots_minus_14": sum(ws) == sum(max_bots) - 14,
            "ws_equals_sum_maxbots_minus_nonzero": sum(ws) == sum(max_bots) - sum(x > 0 for x in max_bots),
            "fractional_ws": any(x % 1 for x in ws),
            "ws_equals_sum_maxbots_over_3": math.isclose(sum(ws), sum(max_bots) / 3, abs_tol=0.001),
            "hits_equal_ws_minus_omissions": hits is not None and sum(hits) == sum(ws) - sum(omissions),
        }
    if kind == "TAGS":
        outer, elapsed, aligned = [], [], []
        invalid = invalid_clock = 0
        onset_checks = Counter()
        for row in rows:
            text = (row.get("value") or "").strip()
            if not text.startswith("{"):
                continue
            try:
                payload = ast.literal_eval(text)
                for event in payload["reactionOrOmission"]:
                    t = float(event["generalTime"])
                    if not math.isfinite(t):
                        invalid += 1
                        continue
                    for field in ("reacted", "correct", "duplicated"):
                        if event[field] not in ("True", "False"):
                            raise ValueError("Unrecognized event boolean")
                    elapsed.append(t)
                    if schedule and (event["reacted"], event["correct"], event["duplicated"]) == ("True", "True", "False"):
                        onset = t - float(event["reactionTime"])
                        if math.isfinite(onset):
                            discrepancy = min(abs(onset - scheduled) for scheduled in schedule)
                            onset_checks["tested"] += 1
                            onset_checks["within_50ms"] += discrepancy <= 0.05
                            onset_checks["within_1s"] += discrepancy <= 1
                    tag_t = measurement(row.get("timestamp") or "")
                    if not math.isfinite(tag_t):
                        invalid_clock += 1
                        continue
                    outer.append(tag_t)
                    aligned.append(tag_t / 1000 - t)
            except (ValueError, SyntaxError, TypeError, KeyError):
                invalid += 1
        return {
            "valid": bool(elapsed) and not invalid,
            "start": min(elapsed, default=None), "stop": max(elapsed, default=None),
            "clock_origin": median(aligned) if aligned else None,
            "clock_origin_range": max(aligned) - min(aligned) if aligned else None,
            "clock_reversals": sum(b < a for a, b in zip(outer, outer[1:])),
            "event_count": len(elapsed), "invalid_clock": invalid_clock,
            "schedule_onset_checks": onset_checks,
        }
    times, weights, coords = [], Counter(), Counter()
    for row in rows:
        try:
            t, w = float(row["timeChecked"]), int(row["weight"])
            col, r = int(row["looked_col"]), int(row["looked_row"])
        except (KeyError, ValueError, TypeError):
            continue
        if math.isfinite(t):
            times.append(t)
            weights[w] += 1
            coords[col, r] += 1
    steps = [b - a for a, b in zip(times, times[1:])]
    return {
        "valid": bool(times) and len(times) == len(rows),
        "start": min(times, default=None), "stop": max(times, default=None),
        "rows": len(rows), "parsed": len(times), "weights": weights,
        "col": [min(x for x, _ in coords), max(x for x, _ in coords)] if coords else [],
        "row": [min(y for _, y in coords), max(y for _, y in coords)] if coords else [],
        "largest_step": max(steps, default=0),
        "duplicate_times": steps.count(0), "backward_times": sum(x < 0 for x in steps),
        "median_positive_step": median([x for x in steps if x > 0]) if any(x > 0 for x in steps) else None,
    }


def candidate_subjects(sessions, task):
    if task == "Cognifit":
        return set()
    required = {"EEG_CGX", "TAGS"} if task.startswith("Slackline") else {"EPOC", "GAME_DATA"}
    return {key[0] for key, streams in sessions.items() if required <= streams.keys()}


def describe(values):
    values = list(values)
    return [round(x, 6) for x in (min(values), median(values), max(values))] if values else []


def good_eeg(q):
    return q["rows"] >= q["rate"] > 0 and q["span"] > 0 and not any(
        q[k] for k in ("bad_width", "bad_schema", "invalid_time", "invalid_counter",
                       "nonfinite_scalp_values", "backward_time", "read_error")
    )


def strict_eeg(q):
    return good_eeg(q) and not any(q[k] for k in (
        "duplicate_time", "counter_steps", "time_gap_gt_100ms", "flat_channels_ge_1s",
        "constant_channels", "range_ge_1000uv_channels", "steps_ge_500uv",
        "vendor_interpolated_rows",
    ))


def report_task(sessions, eeg_results, task, mode, schedule=()):
    stream = "EEG_CGX" if task.startswith("Slackline") else "EPOC"
    behavior = "TAGS" if task.startswith("Slackline") else "GAME_DATA"
    recordings = [eeg_results[k] for k in sessions if k in eeg_results]
    pairs, strict, gaze_pairs = set(), set(), set()
    behaviors, gazes, offsets, good_sessions = [], [], [], set()
    tag_origin_vs_eeg, origin_vs_folder, post_window = [], [], []
    for key, files in sessions.items():
        if behavior in files:
            behaviors.append(behavioral(files[behavior], behavior, schedule))
        if "EYE_TRACKING_DATA" in files:
            gazes.append(behavioral(files["EYE_TRACKING_DATA"], "EYE_TRACKING_DATA"))
        if behavior not in files or stream not in files or not behaviors[-1]["valid"]:
            continue
        b, q = behaviors[-1], eeg_results.get(key, Counter())
        if mode and good_eeg(q):
            pairs.add(key[0])
            good_sessions.add(key)
            if strict_eeg(q):
                strict.add(key[0])
            if "EYE_TRACKING_DATA" in files and gazes[-1]["valid"]:
                gaze_pairs.add(key[0])
        if behavior == "TAGS" and b["clock_origin"] is not None:
            if key[1].isdigit():
                origin_vs_folder.append(b["clock_origin"] - int(key[1]))
            if mode and q["span"]:
                offsets.append(q["span"] - b["stop"])
                post_window.append(b["stop"] > q["span"])
                tag_origin_vs_eeg.append(b["clock_origin"] - q["start"])
    flags = ("bad_schema", "read_error", "bad_width", "invalid_time", "invalid_counter", "duplicate_time",
             "backward_time", "time_gap_gt_100ms", "counter_steps", "nonfinite_scalp_values",
             "flat_channels_ge_1s", "constant_channels", "steps_ge_500uv",
             "range_ge_1000uv_channels", "vendor_interpolated_rows", "nonzero_trigger_rows")
    out = {
        "files": dict(Counter(kind for files in sessions.values() for kind in files)),
        "structural_candidate_sessions": sum(stream in files and behavior in files for files in sessions.values()),
        "behavior_valid": sum(b["valid"] for b in behaviors),
        "eeg_recordings_audited": len(recordings),
        "eeg_rows": sum(q["rows"] for q in recordings),
        "rate_counts": Counter(q["rate"] for q in recordings),
        "eeg_span_seconds_min_median_max": describe(q["span"] for q in recordings if q["span"]),
        "eeg_flagged_files": {key: sum(bool(q[key]) for q in recordings) for key in flags},
        "eeg_flag_counts": {key: sum(q[key] for q in recordings) for key in flags},
        "baseline_qc_files": sum(good_eeg(q) for q in recordings),
        "strict_qc_files": sum(strict_eeg(q) for q in recordings),
        "valid_paired_sessions_under_baseline": len(good_sessions),
        "valid_paired_participants_under_baseline": len(pairs),
        "valid_paired_participants_under_strict": len(strict),
        "baseline_paired_participants_with_valid_gaze": len(gaze_pairs),
    }
    if task.startswith("Slackline"):
        onset_checks = Counter()
        for b in behaviors:
            onset_checks.update(b["schedule_onset_checks"])
        out["timing"] = {
            "schedule_onset_checks": onset_checks,
            "event_rows": sum(b["event_count"] for b in behaviors),
            "missing_or_invalid_outer_timestamps": sum(b["invalid_clock"] for b in behaviors),
            "paired_tag_origin_minus_unix_folder_seconds": describe(origin_vs_folder),
            "pairs_compared_with_eeg_clock": len(tag_origin_vs_eeg),
            "pairs_where_last_event_exceeds_eeg_span": sum(post_window),
            "tag_clock_reversal_files": sum(bool(b["clock_reversals"]) for b in behaviors),
            "tag_origin_range_min_median_max": describe(b["clock_origin_range"] for b in behaviors if b["clock_origin_range"] is not None),
            "eeg_span_minus_last_event_min_median_max": describe(offsets),
        }
        sane_offsets = [x for x in tag_origin_vs_eeg if abs(x) <= 60]
        out["timing"]["tag_origin_vs_eeg_start_within_60s_count"] = len(sane_offsets)
        out["timing"]["tag_origin_vs_eeg_start_within_60s_min_median_max"] = describe(sane_offsets)
    if gazes:
        weights = Counter()
        for g in gazes:
            weights.update(g["weights"])
        out["gaze"] = {
            "valid_files": sum(g["valid"] for g in gazes),
            "rows": sum(g["rows"] for g in gazes), "parsed": sum(g["parsed"] for g in gazes),
            "weight_counts": dict(weights) if len(weights) <= 20 else {"distinct": len(weights)},
            "min_col": min(g["col"][0] for g in gazes if g["col"]),
            "max_col": max(g["col"][1] for g in gazes if g["col"]),
            "min_row": min(g["row"][0] for g in gazes if g["row"]),
            "max_row": max(g["row"][1] for g in gazes if g["row"]),
            "duplicates": sum(g["duplicate_times"] for g in gazes),
            "backward": sum(g["backward_times"] for g in gazes),
            "files_shorter_than_20s": sum(g["stop"] is not None and g["stop"] - g["start"] < 20 for g in gazes),
            "files_shorter_than_252s": sum(g["stop"] is not None and g["stop"] - g["start"] < 252 for g in gazes),
            "largest_gap_seconds_min_median_max": describe(g["largest_step"] for g in gazes),
            "start_min_median_max": describe(g["start"] for g in gazes if g["start"] is not None),
            "stop_min_median_max": describe(g["stop"] for g in gazes if g["stop"] is not None),
            "per_file_median_positive_step_min_median_max": describe(g["median_positive_step"] for g in gazes if g["median_positive_step"] is not None),
        }
    if task == "AttentionRobotsDesktop":
        variants = ("has_hits", "ws_equals_sum_maxbots", "ws_equals_sum_maxbots_plus_14",
                    "ws_equals_sum_maxbots_plus_nonzero", "ws_equals_sum_maxbots_minus_14",
                    "ws_equals_sum_maxbots_minus_nonzero", "hits_equal_ws_minus_omissions",
                    "fractional_ws", "ws_equals_sum_maxbots_over_3", "matches_any_contiguous_block_mean")
        out["scoring"] = {k: sum(b.get(k, False) for b in behaviors) for k in variants}
    if not mode:
        out = {key: value for key, value in out.items() if key in {
            "files", "structural_candidate_sessions", "behavior_valid", "timing", "gaze", "scoring",
        }}
    return out, pairs, strict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--behavior-only", action="store_true")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--expected-md5", help="Published Figshare release file checksum")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be at least one")
    if bool(args.archive) != bool(args.expected_md5):
        parser.error("--archive and --expected-md5 must be supplied together")
    if args.expected_md5 and not re.fullmatch(r"[0-9a-fA-F]{32}", args.expected_md5):
        parser.error("--expected-md5 must be a 32-digit hex checksum")
    try:
        release_verification = {}
        if args.archive:
            with args.archive.open("rb") as handle:
                md5 = hashlib.file_digest(handle, "md5").hexdigest()
            if md5 != args.expected_md5.lower():
                parser.exit(1, "Local archive disagrees with release checksum.\n")
            release_verification = {"archive_matches_published_md5": True, "archive_md5": md5}
        demographics = json.loads((args.dataset / "users_demographics.json").read_text(encoding="utf-8-sig"))
        schedule_data = json.loads((args.dataset / "slackline_flags_info.json").read_text(encoding="utf-8-sig"))
        schedules = {
            level["level"]: [float(flag["flag_spawn_time"]) for flag in level["flags"]]
            for level in schedule_data["slackline_levels_flags_info"]
        }
        by_task = defaultdict(dict)
        collisions = Counter()
        for f in sorted(args.dataset.glob("*/*/*/*.csv")):
            subject, task, session, name = f.relative_to(args.dataset).parts
            if task not in TASKS:
                continue
            kind = next((kind for kind in KINDS if kind in name), None)
            if kind is None:
                continue
            streams = by_task[task].setdefault((subject, session), {})
            if kind in streams:
                collisions[task] += 1
                continue
            streams[kind] = f
        if not by_task or collisions:
            parser.exit(1, "No task data or duplicate streams detected. Resolve the directory structure before auditing.\n")
        result = {"release_verification": release_verification, "behavior_only": args.behavior_only}
        known = {x["user"] for x in demographics}
        folders = {key[0] for sessions in by_task.values() for key in sessions}
        result["demographics"] = {
            "rows": len(demographics), "unique": len(known), "with_task_folder": len(folders),
            "metadata_only": len(known - folders), "task_folder_only": len(folders - known),
            "group_status": dict(Counter(f"{r['group']}/{r['diagnosed']}" for r in demographics)),
        }
        candidates = {task: candidate_subjects(by_task[task], task) for task in TASKS}
        result["structural_coverage"] = {
            "participants_with_eeg": len({key[0] for sessions in by_task.values()
                                         for key, streams in sessions.items() if {"EEG_CGX", "EPOC"} & streams.keys()}),
            "participants_paired_any": len(set().union(*candidates.values())),
            "participants_paired_all_slackline_levels": len(set.intersection(*(candidates[k] for k in TASKS[2:]))),
            "participants_paired_all_gameplay_conditions": len(set.intersection(candidates[TASKS[0]], *(candidates[k] for k in TASKS[2:]))),
        }
        jobs, keys = [], []
        for task, sessions in by_task.items():
            for key, files in sessions.items():
                for kind in ("EPOC", "EEG_CGX"):
                    if kind in files and not args.behavior_only:
                        jobs.append((files[kind], kind))
                        keys.append((task, key))
        eeg_results = defaultdict(dict)
        if jobs:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                for index, ((task, key), summary) in enumerate(zip(keys, pool.map(eeg_job, jobs)), 1):
                    eeg_results[task][key] = summary
                    if index % 50 == 0:
                        print(f"Audited {index}/{len(jobs)} EEG files", file=sys.stderr, flush=True)
        eligible, strict = {}, {}
        for task in TASKS:
            result[task], eligible[task], strict[task] = report_task(
                by_task[task], eeg_results[task], task, not args.behavior_only,
                schedules.get(task.replace("SlacklineLvl", "Level"), ()),
            )
        if not args.behavior_only:
            result["paired_totals"] = {
                "unique_any_task_baseline": len(set().union(*eligible.values())),
                "unique_any_task_strict": len(set().union(*strict.values())),
                "all_three_slackline_levels_baseline": len(set.intersection(*(eligible[k] for k in TASKS[2:]))),
                "all_three_slackline_levels_strict": len(set.intersection(*(strict[k] for k in TASKS[2:]))),
            }
        print(json.dumps(result, indent=2))
    except (OSError, KeyError, TypeError, ValueError, csv.Error):
        parser.exit(1, "Audit failed while reading dataset structure or behavior files.\n")


if __name__ == "__main__":
    main()
