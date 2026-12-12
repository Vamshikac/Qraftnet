"""Serve the simulated EEG monitor and JSON API on localhost."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from qraftnet.acquisition.monitor import Monitor, simulation_from_json
from qraftnet.acquisition.virtual import StateError

ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/monitor.css": ("monitor.css", "text/css; charset=utf-8"),
    "/monitor.js": ("monitor.js", "text/javascript; charset=utf-8"),
}
API = "/api/eeg/v1/"
MAX_BODY = 8192


class VirtualEEGServer(HTTPServer):
    def __init__(self, port=8760, monitor=None):
        self.monitor = monitor if monitor is not None else Monitor()
        super().__init__(("127.0.0.1", port), Handler)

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
        if self.path == API + "state":
            self._json(200, self.server.monitor.snapshot())
        elif self.path in ASSETS:
            name, media_type = ASSETS[self.path]
            self._send(200, media_type, (ROOT / "apps" / "virtual-eeg" / name).read_bytes())
        else:
            self._json(404, {"error": "unknown resource"})

    def do_POST(self):
        if not self._local_request():
            return
        monitor = self.server.monitor
        actions = {
            API + "connect": monitor.connect,
            API + "stop": monitor.stop,
            API + "disconnect": monitor.disconnect,
        }
        if self.path not in actions and self.path != API + "start":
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
                monitor.start(simulation_from_json(body))
            else:
                if body != {}:
                    raise ValueError("this action takes no parameters")
                actions[self.path]()
        except StateError as error:
            self._json(409, {"error": str(error)})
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
    args = parser.parse_args()
    with VirtualEEGServer(args.port) as server:
        print(f"SIMULATED EEG monitor at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
