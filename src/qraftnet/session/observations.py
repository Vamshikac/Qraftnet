"""Time-aligned research observations for one in-memory local session."""
import math
from time import perf_counter

from qraftnet.session.twin import RATE, WINDOW_S, observe_eeg, simulate

WINDOW_MS = WINDOW_S * 1000
MAX_SYNC_MS = 100
MAX_SESSION_MS = 20 * 60 * 1000


def clock_ms():
    return perf_counter() * 1000


def camera_summary(frames, start, end):
    duration = end - start
    tracked = facing = blinks = 0
    samples = [f for f in frames if start - 250 <= f["t"] < end]
    for i, frame in enumerate(samples):
        stop = samples[i + 1]["t"] if i + 1 < len(samples) else end
        span = max(0, min(stop, end, frame["t"] + 250) - max(frame["t"], start))
        if frame["valid"]:
            tracked += span
            facing += span * (not frame["away"])
            blinks += int(frame["blink"] and frame["t"] >= start)
    coverage = tracked / duration
    return {"coverage": coverage, "facing_fraction": facing / tracked if coverage >= 0.70 else None,
            "blink_events": blinks, "quality": "usable" if coverage >= 0.70 else "insufficient_tracking"}


def linked_actions(events, frames, usable_camera):
    """Count game actions with a contemporaneous, usable webcam observation."""
    if not usable_camera:
        return None
    actions = [event for event in events if event["kind"] == "toggle"]
    aligned = turned = 0
    for event in actions:
        prior = next((frame for frame in reversed(frames) if frame["t"] <= event["t"]), None)
        if prior and prior["valid"] and event["t"] - prior["t"] + event["uncertainty"] <= 250:
            aligned += 1
            turned += int(prior["away"])
    return {"actions_with_pose_observation": aligned, "actions_during_sustained_head_turn": turned}


class Session:
    def __init__(self, start_ms, faults=False):
        self.start_ms = start_ms
        self.faults = faults
        self.events = []
        self.frames = []
        self.score = None
        self.run = None
        self.cache = {}
        self.preview = None
        self.finished_ms = None

    def camera_frame(self, data):
        if self.finished_ms is not None:
            return
        t = data["clock_ms"] - self.start_ms
        if 0 <= t < MAX_SESSION_MS and (not self.frames or t > self.frames[-1]["t"]):
            self.frames.append({key: data[key] for key in ("valid", "away", "blink", "yaw", "pitch")} | {"t": t})

    def game_event(self, data, now):
        if self.finished_ms is not None:
            raise ValueError("session_closed")
        if (not isinstance(data["run"], str) or len(data["run"]) > 60
                or not math.isfinite(data["clock_ms"]) or not math.isfinite(data["uncertainty_ms"])
                or not 0 <= data["uncertainty_ms"] <= MAX_SYNC_MS):
            raise ValueError("clock_uncertain")
        t = data["clock_ms"] - self.start_ms
        if not 0 <= t <= min(MAX_SESSION_MS, now - self.start_ms + MAX_SYNC_MS):
            raise ValueError("event_outside_session")
        kind = data["kind"]
        if kind == "score":
            if self.run != data["run"] or not self.events or self.events[-1]["kind"] not in {"timeout", "interruption"}:
                raise ValueError("score_without_terminal_event")
            score = data["score"]
            status = "completed" if self.events[-1]["kind"] == "timeout" else "interrupted"
            if (self.score is not None or score["status"] != status
                    or any(type(score[key]) is not int or not 0 <= score[key] <= 24
                           for key in ("hits", "commissions"))
                    or (status == "interrupted" and score["omissions"] is not None)
                    or (status == "completed" and (type(score["omissions"]) is not int
                                                   or not 0 <= score["omissions"] <= 24))):
                raise ValueError("invalid_score")
            self.score = {key: score[key] for key in ("status", "hits", "commissions", "omissions")}
            return
        if kind not in {"block_start", "toggle", "timeout", "interruption"} or len(self.events) >= 4096:
            raise ValueError("invalid_event")
        if not self.events:
            if kind != "block_start":
                raise ValueError("no_block_start")
            self.run = data["run"]
        elif (data["run"] != self.run or t < self.events[-1]["t"]
              or self.events[-1]["kind"] in {"timeout", "interruption"} or kind == "block_start"):
            raise ValueError("invalid_event_order")
        self.events.append({"kind": kind, "t": t, "uncertainty": data["uncertainty_ms"]})

    def finish(self, now):
        if self.finished_ms is None:
            self.finished_ms = max(0, min(now - self.start_ms, MAX_SESSION_MS))

    def report(self, now):
        elapsed = min(now - self.start_ms, MAX_SESSION_MS) if self.finished_ms is None else self.finished_ms
        observed_camera = [f for f in self.frames[-1:] if elapsed - f["t"] <= 1000]
        block_start = self.events[0]["t"] if self.events else None
        terminal = self.events[-1] if self.events and self.events[-1]["kind"] in {"timeout", "interruption"} else None
        end = min(elapsed, terminal["t"]) if terminal else elapsed
        if block_start is not None:
            end = min(end, block_start + 45000)
        windows = []
        # Retain complete intervals only. Never finalize unseen future samples.
        if block_start is not None:
            for i in range(max(0, int((end - block_start) // WINDOW_MS))):
                start = block_start + i * WINDOW_MS
                stop = start + WINDOW_MS
                if i not in self.cache:
                    eeg = observe_eeg(start, faults=self.faults, fault_index=i)
                    self.cache[i] = eeg
                camera = camera_summary(self.frames, start, stop)
                events = [e for e in self.events if start <= e["t"] < stop]
                frames = [f for f in self.frames if start - 250 <= f["t"] < stop]
                action_links = linked_actions(events, frames, camera["quality"] == "usable")
                windows.append({"start_ms": start, "end_ms": stop,
                                "game_actions": sum(e["kind"] == "toggle" for e in events),
                                "camera": camera,
                                "virtual_eeg": {k: v for k, v in self.cache[i].items() if k != "trace_uv"},
                                "analysis": {"observed_sources": ["game"] + (["webcam"] if camera["quality"] == "usable" else []),
                                             "linked_game_and_pose": action_links,
                                             "attention_score": None,
                                             "status": "descriptive_observations_only"}})
        latest = self.cache[len(windows) - 1] if windows else None
        preview = None
        if block_start is not None and not terminal and self.finished_ms is None:
            n = len(windows)
            t0 = block_start + n * WINDOW_MS
            if self.preview is None or self.preview[0] != n:
                _, trace_info = simulate(t0, faults=self.faults, fault_index=n)
                self.preview = (n, trace_info["trace_uv"])
            count = max(0, int((end - t0) * RATE / 4000))
            preview = self.preview[1][:count]
        return {"schema": "qraftnet-local-session-v1", "research_use": True, "ended": self.finished_ms is not None,
                "elapsed_ms": elapsed, "block_started": block_start is not None,
                "game": {"protocol": "astro-rescue-0.1", "score": self.score,
                         "actions": sum(e["kind"] == "toggle" for e in self.events),
                         "model_status": "withheld_incompatible_balladeer_features"},
                "webcam": observed_camera[0] if observed_camera else None,
                "virtual_eeg": {"origin": "synthetic_digital_twin", "latest": latest, "preview_uv": preview},
                "windows": windows, "combined_attention": None,
                "combined_status": "withheld_no_validated_shared_endpoint"}
