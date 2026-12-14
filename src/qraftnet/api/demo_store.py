"""SQLite persistence for the local demo's immutable descriptive reports."""

from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3

from qraftnet.reporting.demo import build_report


class ReportConflict(ValueError):
    """The UUID already identifies a different saved report."""


class DemoReportStore:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS demo_reports (
                session_id TEXT PRIMARY KEY, status TEXT NOT NULL,
                saved_at TEXT NOT NULL, report_json TEXT NOT NULL
            )""")

    def save(self, summary, archive_state=None):
        report = build_report(summary, archive_state)
        key = report["session_id"]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        payload = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with closing(sqlite3.connect(self.path)) as db, db:
            inserted = db.execute(
                """INSERT INTO demo_reports (session_id, status, saved_at, report_json)
                VALUES (?, ?, ?, ?) ON CONFLICT(session_id) DO NOTHING""",
                (key, report["status"], now, payload),
            ).rowcount
            saved_at, existing = db.execute(
                "SELECT saved_at, report_json FROM demo_reports WHERE session_id = ?", (key,),
            ).fetchone()
            if existing != payload:
                raise ReportConflict("session_report_conflict")
        return {**report, "saved_at": saved_at}, bool(inserted)

    def get(self, session_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT saved_at, report_json FROM demo_reports WHERE session_id = ?", (session_id,),
            ).fetchone()
        return {**json.loads(row[1]), "saved_at": row[0]} if row else None

    def recent(self):
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT session_id, status, saved_at FROM demo_reports ORDER BY rowid DESC LIMIT 50")
            return [{"session_id": key, "status": status, "saved_at": saved_at} for key, status, saved_at in rows]
