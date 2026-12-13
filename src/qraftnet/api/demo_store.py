"""Versioned SQLite repository for finalized local demo derivatives."""
from contextlib import closing
import json
import sqlite3

from qraftnet.api.demo_contract import ARCHIVE_SCHEMA

APP_ID = 0x51524146
VERSION = 1


class DemoConflict(ValueError):
    pass


class DemoStore:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            app_id = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if (app_id, version) == (APP_ID, VERSION):
                return
            if (app_id, version) != (0, 0) or db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                raise ValueError("incompatible_demo_database")
            db.execute("""
                CREATE TABLE demo_reports (
                    schema TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    source_schema TEXT NOT NULL,
                    completion_status TEXT NOT NULL CHECK (completion_status IN ('completed','interrupted','incomplete')),
                    report_json TEXT NOT NULL CHECK (json_valid(report_json)),
                    PRIMARY KEY (schema, session_id)
                ) STRICT, WITHOUT ROWID
            """)
            db.execute(f"PRAGMA application_id={APP_ID}")
            db.execute(f"PRAGMA user_version={VERSION}")

    def connect(self):
        return sqlite3.connect(self.path, timeout=3)

    def save(self, report):
        """Commit one canonical derivative. Identical retries are idempotent."""
        payload = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
        key = report["schema"], report["session_id"]
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            saved = db.execute("SELECT report_json FROM demo_reports WHERE schema=? AND session_id=?", key).fetchone()
            if saved is not None:
                if saved[0] != payload:
                    raise DemoConflict("conflicting_demo_report")
                return False
            db.execute("INSERT INTO demo_reports VALUES (?, ?, ?, ?, ?)",
                       (*key, report["source_schema"], report["status"], payload))
        return True

    def get(self, identity):
        with closing(self.connect()) as db:
            row = db.execute("SELECT report_json FROM demo_reports WHERE schema=? AND session_id=?",
                             (ARCHIVE_SCHEMA, identity)).fetchone()
        return json.loads(row[0]) if row else None
