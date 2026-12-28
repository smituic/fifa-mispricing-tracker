#!/usr/bin/env bash
set -euo pipefail

FILE="$1"
VOLUME=tracker-restore-test
IMAGE=python:3.12-slim

EXPECTED="${FILE##*-rows}"
EXPECTED="${EXPECTED%.db.gz}"

if docker volume inspect "$VOLUME" > /dev/null 2>&1; then
  echo "Volume $VOLUME already exists, remove it first" >&2
  exit 1
fi

START=$SECONDS
gzip -t "$FILE"
docker volume create "$VOLUME" > /dev/null

gunzip -c "$FILE" | docker run --rm -i --network none -v "$VOLUME:/data" "$IMAGE" \
  sh -c 'cat > /data/fifa_tracker.db && chown -R 10001:10001 /data'

RESULT=$(docker run --rm --network none --user 10001 -v "$VOLUME:/data" "$IMAGE" python -c "
import sqlite3
db = sqlite3.connect('/data/fifa_tracker.db')
check = db.execute('PRAGMA integrity_check').fetchone()[0]
rows = db.execute('SELECT COUNT(*) FROM snapshots').fetchone()[0]
print(check, rows)
")

echo "Expected: ok $EXPECTED"
echo "Restored: $RESULT"

if [ "$RESULT" != "ok $EXPECTED" ]; then
  echo "RESTORE TEST FAILED, volume $VOLUME kept for inspection" >&2
  exit 1
fi

docker volume rm "$VOLUME" > /dev/null
echo "RESTORE TEST PASSED in $((SECONDS - START)) seconds, finished $(date -u)"
