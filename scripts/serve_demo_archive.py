"""Launch the local, demo-only archive API on loopback."""
import argparse
import os
from pathlib import Path
import sqlite3
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from qraftnet.api.demo_http import server_for
from qraftnet.api.demo_store import DemoStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8775)
    args = parser.parse_args()
    db = args.database.resolve()
    if db.is_relative_to(REPO) or db.suffix != ".sqlite3":
        parser.error("select a new .sqlite3 file in a private directory outside the repository")
    token = os.environ.get("QRAFTNET_DEMO_TOKEN", "")
    if not 32 <= len(token) <= 256 or not token.isascii() or not token.isalnum():
        parser.error("set QRAFTNET_DEMO_TOKEN to a random ASCII alphanumeric token of at least 32 characters")
    try:
        server = server_for(DemoStore(db), token, args.port)
    except (ValueError, OSError, sqlite3.Error):
        parser.exit(1, "Could not open the demo archive. Check the database location, schema and port.\n")
    with server:
        print(f"QRAFT-Net demo archive ready at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
