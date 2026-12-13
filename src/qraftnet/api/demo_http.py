"""Single-operator loopback routes for the finalized demo archive."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import secrets
import sqlite3
from urllib.parse import urlsplit

from qraftnet.api.demo_contract import ARCHIVE_SCHEMA, SOURCE_SCHEMA, project, session_id
from qraftnet.api.demo_store import DemoConflict

MAX_BODY = 256 * 1024
PREFIX = "/api/demo/v1/sessions/"


class ArchiveHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def log_message(self, *_):
        pass

    def reply(self, status, body):
        data = json.dumps(body, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(data)

    def request_route(self):
        host = f"127.0.0.1:{self.server.server_port}"
        origin = self.headers.get("Origin")
        if self.headers.get("Host") != host or origin not in (None, f"http://{host}"):
            self.reply(403, {"error": "unsupported_origin"})
            return
        path = urlsplit(self.path)
        if self.command == "GET" and self.path == "/api/demo/v1/health":
            self.reply(200, {"status": "ready", "source_schema": SOURCE_SCHEMA, "archive_schema": ARCHIVE_SCHEMA})
            return
        if path.query or not path.path.startswith(PREFIX):
            self.reply(404, {"error": "not_found"})
            return
        header = self.headers.get("Authorization", "")
        supplied = sha256(header.removeprefix("Bearer ").encode()).digest()
        if not header.startswith("Bearer ") or not secrets.compare_digest(supplied, self.server.operator_digest):
            self.reply(401, {"error": "operator_token_required"})
            return
        identity = session_id(path.path.removeprefix(PREFIX))
        if self.command == "GET":
            report = self.server.store.get(identity)
            self.reply(200 if report else 404, report or {"error": "not_found"})
            return
        if self.headers.get_content_type() != "application/json":
            self.reply(415, {"error": "expected_json"})
            return
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
            self.reply(400, {"error": "invalid_body_length"})
            return
        size = int(self.headers["Content-Length"])
        if not 0 < size <= MAX_BODY:
            self.reply(413, {"error": "invalid_body_length"})
            return
        summary = json.loads(self.rfile.read(size))
        report = project(summary, identity)
        created = self.server.store.save(report)
        self.reply(201 if created else 200, {"status": "created" if created else "already_saved",
                                             "session_id": identity, "schema": ARCHIVE_SCHEMA})

    def dispatch(self):
        try:
            self.request_route()
        except DemoConflict:
            self.reply(409, {"error": "conflicting_demo_report"})
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
            self.reply(400, {"error": "invalid_demo_summary"})
        except sqlite3.Error:
            self.reply(503, {"error": "archive_unavailable"})
        except (ConnectionError, TimeoutError):
            return

    do_GET = dispatch
    do_PUT = dispatch


def server_for(store, operator_token, port=8775):
    if not 32 <= len(operator_token) <= 256 or not operator_token.isascii() or not operator_token.isalnum():
        raise ValueError("use a random ASCII alphanumeric operator token of at least 32 characters")
    server = ThreadingHTTPServer(("127.0.0.1", port), ArchiveHandler)
    server.store = store
    server.operator_digest = sha256(operator_token.encode()).digest()
    return server
