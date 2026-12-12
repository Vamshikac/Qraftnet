"""Serve the simulated EEG monitor and JSON API on localhost."""

import argparse
import errno
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import socket
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qraftnet.acquisition.monitor import Monitor, simulation_from_json
from qraftnet.acquisition.replay import ReplayCatalog
from qraftnet.acquisition.virtual import StateError
from qraftnet.ingestion.balladeer import BalladeerDataset, DatasetError

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/monitor.css": ("monitor.css", "text/css; charset=utf-8"),
    "/monitor.js": ("monitor.js", "text/javascript; charset=utf-8"),
}
API = "/api/eeg/v1/"
MAX_BODY = 8192
DEMO_ASSETS = {
    "/integration/": "index.html",
    "/integration/demo.css": "demo.css",
    "/integration/demo.js": "demo.js",
    "/integration/session.js": "session.js",
}
MEDIA = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".png": "image/png"}


class VirtualEEGServer(HTTPServer):
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")

    def __init__(self, port=8760, monitor=None, *, browser_tests=False, replay_catalog=None):
        self.monitor = monitor if monitor is not None else Monitor()
        self.browser_tests = browser_tests
        self.replay_catalog = replay_catalog
        super().__init__(("127.0.0.1", port), Handler)

    def server_bind(self):
        # Windows address reuse can let two monitor versions listen on the same port.
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(3)
        return connection, address


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, media_type, data):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, data):
        self._send(status, "application/json; charset=utf-8",
                   json.dumps(data, allow_nan=False).encode())

    def _local_request(self):
        port = self.server.server_port
        hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
        origin = self.headers.get("Origin")
        if self.headers.get("Host") in hosts and (
            origin is None or origin in tuple(f"http://{host}" for host in hosts)
        ):
            return True
        self._json(403, {"error": "local monitor origin required"})
        return False

    def do_GET(self):
        if not self._local_request():
            return
        path = urlsplit(self.path).path
        if path == API + "state":
            self._json(200, self.server.monitor.snapshot())
        elif path == API + "replay-catalog":
            catalog = self.server.replay_catalog
            self._json(200, {"recordings": catalog.choices() if catalog else [], "physical_available": False})
        elif path in ASSETS:
            name, media_type = ASSETS[path]
            self._send(200, media_type, (ROOT / "apps" / "virtual-eeg" / name).read_bytes())
        else:
            asset = self._demo_asset(path)
            if asset is None:
                self._json(404, {"error": "unknown resource"})
            else:
                self._send(200, MEDIA[asset.suffix], asset.read_bytes())

    def _demo_asset(self, path):
        if path in DEMO_ASSETS:
            return ROOT / "apps" / "integration" / DEMO_ASSETS[path]
        if path.startswith("/game/"):
            game = ROOT / "apps" / "task"
            name = path.removeprefix("/game/")
            if not name or name.endswith("/"):
                name += "index.html"
            asset = (game / name).resolve()
            if asset.is_relative_to(game) and asset.suffix in MEDIA and asset.is_file():
                return asset
        if self.server.browser_tests and path in ("/tests/demo_integration.html", "/tests/demo_integration.js"):
            return ROOT / "tests" / Path(path).name
        return None

    def do_POST(self):
        if not self._local_request():
            return
        monitor = self.server.monitor
        actions = {
            API + "connect": monitor.connect,
            API + "disconnect": monitor.disconnect,
        }
        if self.path not in actions and self.path not in (API + "start", API + "stop", API + "replay"):
            self._json(404, {"error": "unknown resource"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= MAX_BODY:
                raise ValueError("request body exceeds 8192 bytes")
            if size and self.headers.get_content_type() != "application/json":
                raise ValueError("expected application/json")
            body = json.loads(self.rfile.read(size)) if size else {}
            if self.path == API + "start":
                if not isinstance(body, dict):
                    raise ValueError("expected a JSON object")
                session_id = body.pop("session_id", None)
                monitor.start(simulation_from_json(body), session_id=session_id)
            elif self.path == API + "replay":
                if self.server.replay_catalog is None:
                    raise StateError("BALLADEER replay is not configured")
                if not isinstance(body, dict) or body.keys() != {"recording_id"}:
                    raise ValueError("replay requires only recording_id")
                monitor.start_replay(self.server.replay_catalog, body["recording_id"])
            elif self.path == API + "stop":
                if not isinstance(body, dict) or body.keys() - {"session_id"}:
                    raise ValueError("stop accepts only session_id")
                if "session_id" in body and not isinstance(body["session_id"], str):
                    raise ValueError("session_id must be a string")
                monitor.stop(session_id=body.get("session_id"))
            else:
                if body != {}:
                    raise ValueError("this action takes no parameters")
                actions[self.path]()
        except StateError as error:
            self._json(409, {"error": str(error)})
            return
        except DatasetError as error:
            self._json(400, {"error": str(error)})
            return
        except (ValueError, TypeError) as error:
            self._json(400, {"error": str(error)})
            return
        self._json(200, monitor.snapshot())

    def log_message(self, format, *args):
        # Keep routine polling quiet. Request failures still go to stderr.
        if len(args) < 2 or str(args[1]) != "200":
            super().log_message(format, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8760)
    parser.add_argument("--browser-tests", action="store_true", help="Serve the local integration regression page.")
    parser.add_argument("--balladeer-dataset", type=Path, help="Opt in to read-only local BALLADEER replay.")
    args = parser.parse_args()
    replay_catalog = None
    if args.balladeer_dataset:
        from balladeer_multimodal_data import read_behaviour

        try:
            behaviour, _ = read_behaviour(args.balladeer_dataset)
            replay_catalog = ReplayCatalog(BalladeerDataset(args.balladeer_dataset), behaviour)
        except (DatasetError, OSError, KeyError, ValueError):
            parser.error("Could not open the local BALLADEER release for replay.")
    try:
        server = VirtualEEGServer(args.port, browser_tests=args.browser_tests, replay_catalog=replay_catalog)
    except OSError as error:
        if error.errno in (errno.EADDRINUSE, errno.EACCES, 10048, 10013):
            parser.exit(1, f"Cannot bind local EEG port {args.port}. Stop the existing monitor or choose --port.\n")
        raise
    with server:
        print(f"Local EEG monitor at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
