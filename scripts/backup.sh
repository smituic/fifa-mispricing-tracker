#!/usr/bin/env bash
set -euo pipefail
umask 077

cd "$(dirname "$0")/.."

BACKUP_DIR="${BACKUP_DIR:-/var/backups/fifa-tracker}"
LAST_COUNT_FILE="$BACKUP_DIR/last_row_count"

source "${ENV_FILE:-/etc/fifa-backup.env}"

ping_healthcheck() {
  curl -sS --fail --retry 3 --max-time 10 -o /dev/null "$1"
}

report_failure() {
  if [ "$?" -ne 0 ]; then
    ping_healthcheck "$PING_URL/fail" || true
  fi
}
trap report_failure EXIT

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

curl -sS --fail --retry 3 --max-time 300 -o /dev/null -T "$FILE" "${UPLOAD_URL}$(basename "$FILE")"

echo "$ROWS" > "$LAST_COUNT_FILE"
echo "Uploaded: $(basename "$FILE") ($(du -h "$FILE" | cut -f1))"
rm "$FILE"

ping_healthcheck "$PING_URL"
