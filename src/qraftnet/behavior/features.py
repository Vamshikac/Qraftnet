"""Independent, standard-library replay of Astro Rescue schema 2 and 3 demo logs."""
from dataclasses import dataclass, field
import math
from statistics import mean, stdev
from uuid import UUID

FORMATS = {2: "astro-rescue-0.2", 3: "astro-rescue-0.3"}
RULES = {"two-striped": (2, True), "one-plain": (1, False),
         "two-plain": (2, False), "one-striped": (1, True)}
INTERRUPTIONS = {"hidden", "page_exit", "operator_stop", "layout_change"}
SESSION_EVENTS = {"session_start", "session_end", "pause", "resume"}
CAPTURE_MARKERS = SESSION_EVENTS | {"round_prepare", "round_start", "timeout", "interruption"}


def _number(value):
    return (type(value) is int and abs(value) < 2 ** 53
            or type(value) is float and math.isfinite(value))


def _required(condition, message):
    if not condition:
        raise ValueError(message)


def _balanced(items, columns):
    rows = len(items) // columns
    row_counts, quadrant_counts = [0] * rows, [0] * 4
    for index, target in enumerate(items):
        if target:
            row, col = divmod(index, columns)
            row_counts[row] += 1
            quadrant_counts[2 * (row >= rows // 2) + (col >= columns // 2)] += 1
    return all(max(counts) - min(counts) <= 1 for counts in (row_counts, quadrant_counts))


def _target_positions(config, varied):
    seed, columns = config.get("seed"), config.get("columns")
    quotas = [config.get(key) for key in ("targets", "antennaOnly", "stripesOnly", "neither")]
    _required(type(seed) is int and 0 < seed < 2147483647 and type(columns) is int and columns > 0
              and all(type(n) is int and n >= 0 and n % 2 == 0 for n in quotas),
              "Invalid board dimensions, quotas or seed")
    total = sum(quotas)
    _required(quotas[0] > 0 and columns % 2 == 0 and total % (columns * 2) == 0,
              "Invalid balanced grid")
    if varied:
        rotation = config.get("colorRotation")
        _required(quotas == [6, 8, 8, 2] and type(rotation) is int and 0 <= rotation < 3,
                  "Invalid varied layout")
        # The varied template has one target then three distractors for each shape.
        template = [True, False, False, False] * 6
    else:
        template = [True] * quotas[0] + [False] * (total - quotas[0])
    for _ in range(10000):
        cells = template.copy()
        for index in range(total - 1, 0, -1):
            seed = seed * 16807 % 2147483647
            swap = int(seed / 2147483647 * (index + 1))
            cells[index], cells[swap] = cells[swap], cells[index]
        if _balanced(cells, columns):
            return {f"cell-{i + 1}": target for i, target in enumerate(cells)}
    raise ValueError("No balanced layout for this seed")


@dataclass
class Round:
    block: str
    id: str
    rule: str | None
    seed: int
    duration: int
    cells: dict
    prepared: float | None = None
    start: float | None = None
    frame_delay: float | None = None
    timeout_delay: float | None = None
    interruption: str | None = None
    status: str = "not_started"
    selected: set = field(default_factory=set)
    first: dict = field(default_factory=dict)
    deselections: int = 0
    toggles: int = 0
    timestamp_count: int = 0

    def apply(self, event):
        kind, now = event["type"], event["tMs"]
        if self.status == "not_started" and kind == "round_prepare":
            self.status = "incomplete"
            self.prepared = now
            return
        _required(self.status == "incomplete", "Round has no prepare marker or already ended")
        if kind == "round_start" and self.start is None:
            self.start = now
            frame = event.get("frameTMs")
            if _number(frame) and 0 <= frame <= now:
                self.frame_delay = now - frame
        elif kind == "interruption" and isinstance(event.get("reason"), str) and event["reason"] in INTERRUPTIONS:
            self.interruption = event["reason"]
            self.status = "interrupted"
        elif kind == "timeout" and self.start is not None and now >= self.start + self.duration:
            self.timeout_delay = now - (self.start + self.duration)
            self.status = "completed"
        elif kind == "toggle" and self.start is not None and now < self.start + self.duration:
            item = event.get("itemId")
            _required(isinstance(item, str) and item in self.cells, "Invalid toggled cell")
            self.toggles += 1
            timestamp = event.get("inputTMs")
            if _number(timestamp) and 0 <= timestamp <= now:
                self.timestamp_count += 1
            if item in self.selected:
                self.selected.remove(item)
                self.deselections += 1
            else:
                self.selected.add(item)
                self.first.setdefault(item, now - self.start)
        else:
            raise ValueError("Invalid round event or timestamp")


def _manifest(data):
    _required(isinstance(data, dict), "Expected an Astro Rescue demo object")
    schema, protocol = data.get("schemaVersion"), data.get("protocol")
    _required(type(schema) is int and schema in FORMATS and isinstance(protocol, dict)
              and protocol.get("version") == FORMATS[schema] and data.get("purpose") == "synthetic_demo",
              "Expected an Astro Rescue schema 2 or 3 demo")
    blocks = protocol.get("blocks")
    _required(isinstance(blocks, list) and blocks, "Missing mission manifest")
    varied = schema == 3
    grouped, ids = {}, set()
    for block in blocks:
        _required(isinstance(block, dict) and isinstance(block.get("id"), str) and block["id"]
                  and block["id"] not in grouped and isinstance(block.get("rounds"), list) and block["rounds"],
                  "Invalid mission manifest")
        block_id = block["id"]
        rule = block.get("ruleId") if varied else None
        if varied:
            known = protocol.get("rules")
            saved = known.get(rule) if isinstance(known, dict) and isinstance(rule, str) else None
            _required(isinstance(saved, dict) and rule in RULES and saved.get("id") == rule
                      and type(saved.get("antennae")) is int and type(saved.get("striped")) is bool
                      and (saved["antennae"], saved["striped"]) == RULES[rule], "Invalid rule definition")
        grouped[block_id] = []
        for config in block["rounds"]:
            _required(isinstance(config, dict) and isinstance(config.get("id"), str) and config["id"]
                      and config["id"] not in ids and type(config.get("durationMs")) is int
                      and 0 < config["durationMs"] < 2 ** 53 and config.get("ruleId") == rule
                      and config.get("layout") == ("balanced-v2" if varied else "balanced-v1"),
                      "Invalid round manifest")
            ids.add(config["id"])
            cells = _target_positions(config, varied)
            grouped[block_id].append(Round(block_id, config["id"], rule, config["seed"],
                                           config["durationMs"], cells))
    return grouped


def _replay(events, rounds):
    _required(isinstance(events, list), "Missing raw gameplay events")
    previous, index = -1, 0
    terminal = None
    pauses = []
    for seq, event in enumerate(events, 1):
        _required(isinstance(event, dict) and type(event.get("seq")) is int and event["seq"] == seq
                  and _number(event.get("tMs")) and 0 <= event["tMs"] and event["tMs"] >= previous
                  and terminal is None and isinstance(event.get("type"), str), "Invalid event sequence")
        previous = event["tMs"]
        kind = event["type"]
        active = index < len(rounds) and rounds[index].status == "incomplete"
        paused = bool(pauses and pauses[-1][1] is None)
        if kind in SESSION_EVENTS:
            _required("blockId" in event and event["blockId"] is None
                      and "roundId" not in event and "ruleId" not in event, "Invalid session event scope")
        if seq == 1:
            _required(kind == "session_start", "Missing session start")
        elif kind == "pause" and not active and not paused and 0 < index < len(rounds):
            pauses.append([previous, None])
        elif kind == "resume" and paused:
            pauses[-1][1] = previous
        elif kind == "session_end" and not active:
            terminal = event.get("status")
            _required(terminal == ("completed" if index == len(rounds) else "incomplete"),
                      "Invalid session completion status")
        else:
            _required(not paused and index < len(rounds), "Invalid round progression")
            current = rounds[index]
            _required((event.get("blockId"), event.get("roundId"), event.get("ruleId"))
                      == (current.block, current.id, current.rule), "Invalid round scope or rule")
            current.apply(event)
            if current.status == "completed":
                index += 1
    return terminal or "incomplete", pauses


def _timing(values):
    ordered = sorted(values)
    count = len(ordered)

    def quantile(p):
        index = (count - 1) * p
        lo = math.floor(index)
        return ordered[lo] + (index - lo) * (ordered[math.ceil(index)] - ordered[lo])

    return {"count": count, "mean_ms": mean(ordered) if count else None,
            "median_ms": quantile(.5) if count else None,
            "iqr_ms": quantile(.75) - quantile(.25) if count > 1 else None,
            "sample_sd_ms": stdev(ordered) if count > 1 else None}


def _summary(rounds):
    completed = [r for r in rounds if r.status == "completed"]
    scored = sum(r.duration for r in completed)
    result = {"planned_rounds": len(rounds), "planned_ms": sum(r.duration for r in rounds), "scored_ms": scored,
              **{f"{status}_rounds": sum(r.status == status for r in rounds)
                 for status in ("completed", "interrupted", "incomplete", "not_started")}, "metrics": None}
    if not completed:
        return result
    targets = sum(sum(r.cells.values()) for r in completed)
    distractors = sum(len(r.cells) for r in completed) - targets
    hits = sum(sum(r.cells[item] for item in r.selected) for r in completed)
    commissions = sum(len(r.selected) for r in completed) - hits
    distinct = sum(len(r.first) for r in completed)
    deselections = sum(r.deselections for r in completed)
    result["metrics"] = {
        "targets": targets, "distractors": distractors, "hits": hits, "omissions": targets - hits,
        "commissions": commissions, "correct_rejections": distractors - commissions,
        "hit_rate": hits / targets, "omission_rate": (targets - hits) / targets,
        "commission_rate": commissions / distractors if distractors else None,
        "selection_precision": hits / (hits + commissions) if hits + commissions else None,
        "distinct_cells": distinct, "selections": sum(r.toggles for r in completed) - deselections,
        "deselections": deselections, "interaction_rate": distinct * 60000 / scored,
        "first_target_selection": _timing(t for r in completed for item, t in r.first.items() if r.cells[item]),
        "first_interaction": _timing(next(iter(r.first.values())) for r in completed if r.first),
    }
    return result


def _round_features(round_):
    started = round_.start is not None
    return {"round_id": round_.id, "rule_id": round_.rule or "two-striped", "seed": round_.seed,
            "status": round_.status, **_summary([round_]),
            "quality": {"grid_onset_logged": started, "interruption": round_.interruption,
                        "observed_toggles": round_.toggles if started else None,
                        "prepare_to_onset_ms": round_.start - round_.prepared if started else None,
                        "frame_to_onset_ms": round_.frame_delay, "timeout_late_ms": round_.timeout_delay,
                        "input_timestamp_count": round_.timestamp_count}}


def _capture_session(data):
    events = data["events"]
    if "capture" not in data:
        _required(not any("sessionId" in event or "stimulusId" in event for event in events),
                  "Capture metadata is missing for identified events")
        return {}
    capture = data["capture"]
    _required(isinstance(capture, dict), "Invalid session capture metadata")
    session_id, clock = capture.get("sessionId"), capture.get("clock")
    _required(isinstance(session_id, str), "Missing capture session ID")
    identity = UUID(session_id)
    anchors = capture.get("anchors")
    _required(identity.version == 4 and str(identity) == session_id and isinstance(clock, dict)
              and capture.get("version") == "astro-rescue-capture-1"
              and capture.get("protocolVersion") == data["protocol"]["version"]
              and clock.get("domain") == "browser-performance" and clock.get("unit") == "ms"
              and _number(clock.get("originMs")) and clock["originMs"] >= 0
              and isinstance(anchors, list), "Invalid session capture metadata")
    markers = []
    for event in events:
        _required(event.get("sessionId") == session_id, "Event session ID does not match its capture")
        if event["type"] == "toggle":
            _required(event.get("stimulusId") == f"{event['roundId']}/{event['itemId']}",
                      "Event stimulus ID does not match its round and cell")
        else:
            _required("stimulusId" not in event, "Unexpected stimulus ID on a boundary event")
        if event["type"] in CAPTURE_MARKERS:
            markers.append(event)
    _required(len(markers) == len(anchors), "Incorrect capture timing-anchor count")
    for event, anchor in zip(markers, anchors):
        seq, stamp = event["seq"], event["tMs"]
        _required(isinstance(anchor, dict)
                  and anchor.get("anchorId") == f"{session_id}:{seq}"
                  and type(anchor.get("eventSeq")) is int and anchor["eventSeq"] == seq
                  and anchor.get("eventType") == event["type"] and "blockId" in anchor and "roundId" in anchor
                  and anchor["blockId"] == event["blockId"] and anchor["roundId"] == event.get("roundId")
                  and _number(anchor.get("tMs")) and anchor["tMs"] == stamp and _number(anchor.get("browserMs"))
                  and abs(anchor["browserMs"] - (clock["originMs"] + stamp)) <= 1e-6,
                  "Capture timing anchor does not match its gameplay event")
    return {"session_id": session_id}


def extract_behavior_features(data):
    """Recompute features from the manifest and raw events. Ignore cached browser results."""
    groups = _manifest(data)
    rounds = [r for group in groups.values() for r in group]
    status, pauses = _replay(data.get("events"), rounds)
    _required(data.get("status", status) == status, "Exported session status disagrees with replay")
    identity = _capture_session(data)
    closed = [(start, end) for start, end in pauses if end is not None]
    missions = []
    for block_id, group in groups.items():
        summary = _summary(group)
        state = ("completed" if summary["completed_rounds"] == len(group)
                 else "not_started" if summary["not_started_rounds"] == len(group) else "incomplete")
        missions.append({"block_id": block_id, "rule_id": group[0].rule or "two-striped",
                         "status": state, **summary, "rounds": [_round_features(r) for r in group]})
    return {"feature_schema": "astro-rescue-behavior-1", "source_schema": data["schemaVersion"], **identity,
            "purpose": data["purpose"], "protocol": data["protocol"]["version"],
            "session": {"status": status, "planned_missions": len(missions),
                        "completed_missions": sum(m["status"] == "completed" for m in missions),
                        **_summary(rounds), "breaks": {"closed": len(closed), "open": len(pauses) - len(closed),
                                                      "closed_ms": sum(end - start for start, end in closed)}},
            "missions": missions}
