#!/usr/bin/env bash
set -euo pipefail
umask 077

cd "$(dirname "$0")/.."

BACKUP_DIR="${BACKUP_DIR:-/var/backups/fifa-tracker}"
LAST_COUNT_FILE="$BACKUP_DIR/last_row_count"

mkdir -p "$BACKUP_DIR"

ROWS=$(docker compose exec -T api python - < scripts/backup_db.py)

LAST_ROWS=0
if [ -f "$LAST_COUNT_FILE" ]; then
  LAST_ROWS=$(cat "$LAST_COUNT_FILE")
fi

if [ "$ROWS" -lt "$LAST_ROWS" ]; then
  echo "Row count went down from $LAST_ROWS to $ROWS, stopping" >&2
  exit 1
fi

FILE="$BACKUP_DIR/fifa_tracker-$(date -u +%Y%m%dT%H%M%SZ)-rows$ROWS.db.gz"
docker compose exec -T api cat /tmp/backup.db | gzip > "$FILE"
gzip -t "$FILE"
docker compose exec -T api rm /tmp/backup.db

echo "$ROWS" > "$LAST_COUNT_FILE"
echo "Backup OK: $FILE"
ls -lh "$FILE"
