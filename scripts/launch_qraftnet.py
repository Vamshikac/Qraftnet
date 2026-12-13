"""Loopback-only QRAFT-Net research dashboard and session API."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
import subprocess
import sys
from threading import Event, RLock, Thread
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen
import webbrowser

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from qraftnet.session.observations import MAX_SESSION_MS, Session, clock_ms

ASSETS = {
    "/": "apps/integration/index.html", "/integration/app.js": "apps/integration/app.js",
    "/integration/style.css": "apps/integration/style.css",
    "/integration/game-clock.js": "apps/integration/game-clock.js",
    "/integration/game-score.js": "apps/integration/game-score.js",
    "/task/": "apps/task/index.html", "/task/game.js": "apps/task/game.js",
    "/task/game.css": "apps/task/game.css", "/task/event-log.js": "apps/task/event-log.js",
    "/task/protocol.js": "apps/task/protocol.js", "/task/scoring.js": "apps/task/scoring.js",
    "/task/assets/lumen-orbit.png": "apps/task/assets/lumen-orbit.png",
}


class Runtime:
    def __init__(self, camera_python=None, camera_model=None):
        self.lock = RLock()
        self.token = self.session = self.camera = None
        self.status = "off"
        self.last_seen = 0
        self.camera_python, self.camera_model = camera_python, camera_model

    def stop_camera(self):
        if self.camera is not None:
            self.camera.terminate()
            self.camera = None
        self.status = "off"

    def start(self, faults):
        self.stop_camera()
        self.token = secrets.token_urlsafe(24)
        self.last_seen = clock_ms()
        self.session = Session(self.last_seen, faults)
        return self.token

    def start_camera(self):
        if self.session.finished_ms is not None:
            raise ValueError("session_closed")
        if self.camera is not None:
            return
        if not self.camera_python or not self.camera_model:
            self.status = "camera_runtime_unavailable"
            return
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            process = subprocess.Popen(
                [str(self.camera_python), "-B", "-u", str(REPO / "scripts/qraftnet_camera_worker.py"),
                 "--model", str(self.camera_model)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, creationflags=flags,
            )
        except OSError:
            self.status = "camera_runtime_unavailable"
            return
        self.camera = process
        self.status = "starting"
        Thread(target=self.read_camera, args=(process, self.session), daemon=True).start()

    def watchdog(self, stop):
        while not stop.wait(1):
            with self.lock:
                if not self.session or self.session.finished_ms is not None:
                    continue
                now = clock_ms()
                if now - self.session.start_ms >= MAX_SESSION_MS:
                    self.session.finish(now)
                    self.stop_camera()
                elif self.camera is not None and now - self.last_seen > 8000:
                    self.stop_camera()
                    self.status = "camera_disconnected_dashboard"

    def read_camera(self, process, session):
        with process.stdout:
            for line in process.stdout:
                # Library logs are ignored. Only this worker's numeric observations enter the session.
                try:
                    frame = json.loads(line)
                except ValueError:
                    continue
                with self.lock:
                    if self.camera is not process:
                        break
                    if "status" in frame:
                        self.status = frame["status"]
                    else:
                        session.camera_frame(frame)
                        self.status = "tracking" if frame["valid"] else "calibrating_or_face_missing"
        process.wait()
        with self.lock:
            if self.camera is process:
                self.camera = None
                if self.status != "camera_unavailable":
                    self.status = "camera_worker_stopped"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, value, status=200, content_type="application/json"):
        body = (json.dumps(value, allow_nan=False).encode() if content_type == "application/json"
                else value)
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except ConnectionError:
            return

    def valid_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.valid_host():
            return self.reply({"error": "invalid_host"}, 403)
        url = urlsplit(self.path)
        runtime = self.server.runtime
        if url.path == "/api/health":
            return self.reply({"app": "qraftnet-local-session-v1"})
        if url.path == "/api/clock":
            return self.reply({"clock_ms": clock_ms()})
        if url.path == "/api/status":
            token = parse_qs(url.query).get("token", [""])[0]
            with runtime.lock:
                if not runtime.token or not secrets.compare_digest(runtime.token, token):
                    return self.reply({"error": "unknown_session"}, 404)
                runtime.last_seen = clock_ms()
                report = runtime.session.report(runtime.last_seen)
                report["camera_status"] = runtime.status
            return self.reply(report)
        asset = ASSETS.get(url.path)
        if not asset:
            return self.reply({"error": "not_found"}, 404)
        path = REPO / asset
        data = path.read_bytes()
        if url.path == "/task/game.js" and url.query == "integrated":
            for original, bridge in ((b'./event-log.js', b'/integration/game-clock.js'),
                                     (b'./scoring.js', b'/integration/game-score.js')):
                if data.count(original) != 1:
                    return self.reply({"error": "incompatible_game_module"}, 409)
                data = data.replace(original, bridge)
        elif url.path == "/task/" and url.query == "integrated":
            if data.count(b'game.js') != 1:
                return self.reply({"error": "incompatible_game_entry"}, 409)
            data = data.replace(b'game.js', b'game.js?integrated')
        mime = "text/javascript" if path.suffix == ".js" else mimetypes.guess_type(path)[0]
        return self.reply(data, content_type=mime)

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if not self.valid_host() or self.headers.get("Origin") != origin:
            return self.reply({"error": "invalid_origin"}, 403)
        runtime = self.server.runtime
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError("invalid_body_size")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("invalid_body")
            with runtime.lock:
                if self.path == "/api/start":
                    return self.reply({"token": runtime.start(body.get("faults") is True)})
                token = body.get("token")
                if not runtime.token or not isinstance(token, str) or not secrets.compare_digest(runtime.token, token):
                    return self.reply({"error": "unknown_session"}, 404)
                if self.path == "/api/event":
                    runtime.session.game_event(body, clock_ms())
                elif self.path == "/api/camera":
                    if body.get("enabled") is True:
                        runtime.start_camera()
                    else:
                        runtime.stop_camera()
                elif self.path == "/api/end":
                    runtime.session.finish(clock_ms())
                    runtime.stop_camera()
                else:
                    return self.reply({"error": "not_found"}, 404)
            return self.reply({"ok": True})
        except (ValueError, TypeError, KeyError):
            return self.reply({"error": "invalid_or_unsynchronized_input"}, 400)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--camera-python", type=Path)
    parser.add_argument("--camera-model", type=Path)
    args = parser.parse_args()
    neighbour = REPO.parent / "NeuroFocus"
    python = args.camera_python or neighbour / ".venv_twin/Scripts/python.exe"
    model = args.camera_model or neighbour / "models/face_landmarker.task"
    runtime = Runtime(python if python.is_file() else None, model if model.is_file() else None)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError:
        url = f"http://127.0.0.1:{args.port}"
        try:
            with urlopen(url + "/api/health", timeout=2) as response:
                existing = json.load(response).get("app") == "qraftnet-local-session-v1"
        except (OSError, ValueError):
            existing = False
        if not existing:
            parser.exit(1, "Could not bind the local QRAFT-Net port.\n")
        print(f"QRAFT-Net already running at {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        return
    with server:
        server.runtime = runtime
        stop = Event()
        Thread(target=runtime.watchdog, args=(stop,), daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"QRAFT-Net ready at {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            runtime.stop_camera()

if __name__ == "__main__":
    main()
