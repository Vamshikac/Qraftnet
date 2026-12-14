"""Run the self-contained QRAFT-Net reporting demo on localhost."""

import argparse
import json
from pathlib import Path
import sqlite3
import sys
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from qraftnet.api.demo_store import DemoReportStore, ReportConflict
from qraftnet.reporting.demo import valid_session_id
from scripts.run_virtual_eeg import BalladeerDataset, DatasetError, Handler, MEDIA, ReplayCatalog, VirtualEEGServer
from scripts.setup_webcam_assets import FILES

REPORTS = "/api/demo/v1/reports"
MAX_SUMMARY_BYTES = 512 * 1024
PORTAL_ASSETS = {
    "/": ("portal", "index.html"),
    "/portal.css": ("portal", "portal.css"),
    "/portal.js": ("portal", "portal.js"),
    "/parent-report.js": ("portal", "parent-report.js"),
    "/assessment.js": ("portal", "assessment.js"),
    "/assessment.css": ("portal", "assessment.css"),
    "/monitor/": ("virtual-eeg", "index.html"),
    "/webcam/": ("webcam", "index.html"),
    **{f"/webcam/{name}": ("webcam", name) for name in
       ("webcam.css", "webcam.js", "capture.js", "observations.js", "scored-observations.js")},
    **{f"/webcam/vendor/{name}": ("webcam", f"vendor/{name}") for name in (*FILES, "face_landmarker.task")},
}
MEDIA_TYPES = {**MEDIA, ".mjs": "text/javascript; charset=utf-8",
               ".wasm": "application/wasm", ".task": "application/octet-stream", ".jpg": "image/jpeg"}


class PortalServer(VirtualEEGServer):
    def __init__(self, port, store, *, browser_tests=False, replay_catalog=None):
        super().__init__(port, replay_catalog=replay_catalog)
        self.store = store
        self.portal_browser_tests = browser_tests
        self.RequestHandlerClass = PortalHandler


class PortalHandler(Handler):
    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        testing = self.server.portal_browser_tests and "portal-test" in parse_qs(url.query)
        if path == "/" and testing:
            if self._local_request():
                portal = (ROOT / "apps/portal/index.html").read_text(encoding="utf-8")
                self._send_test_page(portal)
            return
        if path == "/assessment/":
            if self._local_request():
                game = (ROOT / "apps/task/index.html").read_text(encoding="utf-8")
                extras = (ROOT / "apps/portal/assessment.html").read_text(encoding="utf-8")
                game = game.replace("<head>", '<head>\n  <base href="/game/">', 1)
                game = game.replace("</head>", '  <link rel="stylesheet" href="/assessment.css">\n'
                                    '  <script type="module" src="/assessment.js"></script>\n</head>', 1)
                game = game.replace("</body>", extras + "\n</body>", 1)
                if testing:
                    self._send_test_page(game)
                else:
                    self._send(200, MEDIA[".html"], game.encode())
            return
        if path == REPORTS or path.startswith(REPORTS + "/"):
            if self._local_request():
                self._report_response(path)
            return
        asset = PORTAL_ASSETS.get(path)
        if asset:
            if self._local_request():
                self._asset(ROOT / "apps" / asset[0] / asset[1])
            return
        if self.server.portal_browser_tests and path in ("/tests/demo_portal.html", "/tests/demo_portal.js"):
            if self._local_request():
                self._asset(ROOT / "tests" / Path(path).name)
            return
        if self.server.portal_browser_tests and path == "/tests/webcam-vendor-portrait.jpg":
            if self._local_request():
                self._asset(ROOT / "tmp" / "webcam-vendor-portrait.jpg")
            return
        super().do_GET()

    def _send_test_page(self, html):
        page = html.replace("</head>", '<script type="module" src="/tests/demo_portal.js"></script>\n</head>', 1)
        self._send(200, MEDIA[".html"], page.encode())

    def _asset(self, path):
        if path.is_file():
            self._send(200, MEDIA_TYPES[path.suffix], path.read_bytes())
        else:
            self._json(404, {"error": "local_asset_unavailable"})

    def _report_response(self, path):
        try:
            if path == REPORTS:
                self._json(200, {"reports": self.server.store.recent()})
                return
            key = path.removeprefix(REPORTS + "/")
            report = self.server.store.get(key) if valid_session_id(key) else None
            self._json(200, report) if report else self._json(404, {"error": "report_unavailable"})
        except sqlite3.Error:
            self._json(503, {"error": "local_report_store_unavailable"})

    def do_POST(self):
        if self.path != REPORTS:
            super().do_POST()
            return
        if not self._local_request():
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_SUMMARY_BYTES or self.headers.get_content_type() != "application/json":
                raise ValueError
            summary = json.loads(self.rfile.read(size))
            archive_state = (
                self.server.monitor.snapshot()
                if isinstance(summary, dict) and valid_session_id(summary.get("historical_playback_id"))
                else None
            )
            report, created = self.server.store.save(summary, archive_state)
        except ReportConflict:
            self._json(409, {"error": "session_report_conflict"})
        except (KeyError, TypeError, ValueError, RecursionError):
            self._json(400, {"error": "invalid_demo_session"})
        except sqlite3.Error:
            self._json(503, {"error": "local_report_store_unavailable"})
        else:
            self._json(201 if created else 200, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--db", type=Path, default=ROOT / "tmp" / "qraftnet-demo.sqlite3")
    parser.add_argument("--balladeer-dataset", type=Path, help="Opt in to read-only local BALLADEER replay.")
    parser.add_argument("--browser-tests", action="store_true", help="Serve the local portal regression page.")
    options = parser.parse_args()
    path = options.db.resolve()
    if path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / "tmp"):
        parser.error("Use the ignored tmp folder or a private path outside the repository for the database.")
    try:
        catalog = None
        if options.balladeer_dataset:
            from balladeer_multimodal_data import read_behaviour

            behaviour, _ = read_behaviour(options.balladeer_dataset)
            catalog = ReplayCatalog(BalladeerDataset(options.balladeer_dataset), behaviour)
        server = PortalServer(options.port, DemoReportStore(path), browser_tests=options.browser_tests, replay_catalog=catalog)
    except (DatasetError, KeyError, ValueError):
        parser.exit(1, "Could not open the local BALLADEER release for replay.\n")
    except (OSError, sqlite3.Error):
        parser.exit(1, "Cannot start the local portal. Check the database path and port.\n")
    with server:
        print(f"QRAFT-Net demo portal at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
