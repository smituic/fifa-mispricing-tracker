# Service level objectives

An SLO is a target for something measured over a set period. Both use a rolling 30 days. Fix steps are in the [runbook](runbook.md).

## 1. Snapshot success

**Measured:** for each live sport, the share of 2-hour slots in which at least one price row was saved.

**Target:** 98% over 30 days (353 of 360 slots), per sport. That allows 7 missed slots, or 14 hours: enough to sleep through one failure and fix it.

**How to measure:**

VM SSH

```
cd ~/fifa-mispricing-tracker
sudo docker compose exec -T api python - <<'EOF'
import sqlite3, time
c = sqlite3.connect('file:/data/fifa_tracker.db?mode=ro', uri=True)
now = int(time.time()) // 7200
slot = "CAST(strftime('%s', timestamp) AS INTEGER) / 7200"
sql = f'SELECT COUNT(DISTINCT {slot}) FROM snapshots WHERE sport = ? AND {slot} BETWEEN ? AND ?'
for s in ['nfl', 'nba', 'nhl']:
    print(s, c.execute(sql, (s, now - 360, now - 1)).fetchone()[0], 'of 360')
EOF
```

**On 2026-12-28:**

| Sport | Slots with data | Result |
| --- | --- | --- |
| NFL | 360 of 360 | 100%, met |
| NBA | 360 of 360 | 100%, met |
| NHL | 355 of 360 | 98.6%, met |

NHL missed 5 slots on December 15 (UTC). NFL and NBA saved data, so the app was running. The cause is unknown.

**If missed:** find the missed slots and their cause, using cases 1 and 2 of the runbook. No new features until the cause is fixed. Write a postmortem if one incident caused the miss.

**Limits of this measure:**

- A slot counts even if only some matches were saved.
- A live sport with no games or no odds counts as missed.
- The sport list in the command must match the live sports in `app/core/config.py`.

## 2. Backup freshness

**Measured:** the number of days (UTC) with at least one successful upload.

**Target:** 29 of the last 30 days. One missed night is allowed.

**How to measure:**

VM SSH

```
sudo journalctl -u fifa-backup --since "30 days ago" --no-pager | grep -oE "Uploaded: fifa_tracker-[0-9]{8}" | sort -u | wc -l
```

**On 2026-12-28:** 1 of 1. Backups started that day, so the first full 30-day number is due on January 26, 2027.

**If missed:** follow case 3 of the runbook and run a backup by hand. Make no database changes until a new backup has uploaded.

**Limits of this measure:** it shows that uploads ran, not that the files can be restored. See the restore test in [restore.md](restore.md).
