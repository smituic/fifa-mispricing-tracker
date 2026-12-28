import sqlite3
from pathlib import Path

SOURCE = "file:/data/fifa_tracker.db?mode=ro"
COPY = "/tmp/backup.db"

Path(COPY).unlink(missing_ok=True)

source = sqlite3.connect(SOURCE, uri=True)
copy = sqlite3.connect(COPY)
source.backup(copy)
source.close()

result = copy.execute("PRAGMA integrity_check").fetchone()[0]
if result != "ok":
    raise SystemExit(f"integrity_check failed: {result}")

rows = copy.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
copy.execute("PRAGMA journal_mode=DELETE")
copy.close()

print(rows)
