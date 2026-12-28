# Database backup and restore

## What is backed up

- The SQLite database `/data/fifa_tracker.db` in the `tracker-data` Docker volume.
- The nightly backup does not include secrets or tunnel settings. These are saved separately, see below.

## Secrets saved outside the VM

Saved by hand as secure notes in my password manager, and checked against the originals on 2026-12-28. Update a note whenever its file changes.

| Note name | File on the VM |
| --- | --- |
| `tracker .env` | `~/fifa-mispricing-tracker/.env` |
| `tracker fifa-backup.env` | `/etc/fifa-backup.env` |
| `tracker tunnel config.yml` | `/etc/cloudflared/config.yml` |
| `tracker tunnel credentials` (name ends with a short ID) | the `credentials-file` path named in `config.yml` |

Not saved: the Cloudflare account certificate `cert.pem`. It is not needed to run the existing tunnel. If it is needed to manage tunnels, `cloudflared tunnel login` creates a new one.

## How it works

`scripts/backup.sh` runs on the VM every night at 09:00 UTC (`deploy/fifa-backup.timer`):

1. Snapshots the live database with SQLite's backup API.
2. Runs `PRAGMA integrity_check` and counts the rows in `snapshots`.
3. Stops if the count is lower than at the last successful backup.
4. Compresses the copy and uploads it to a private Oracle Object Storage bucket.
5. Pings Healthchecks.io: success after the upload, `/fail` on error.

Secrets live in `/etc/fifa-backup.env` (root only, mode 600): `UPLOAD_URL` and `PING_URL`.
The upload URL is a write-only pre-authenticated request. It **expires on 2027-12-28** and must be replaced before then.

Retention: a backup is deleted 14 days after upload. The bucket is versioned, so the deleted version is kept for about 14 more days.

At most about one day of data is lost, plus longer if backups have been failing.

## Restore test

Safe to run at any time. It uses a scratch volume, has no network and starts no app.

1. In the Oracle Console, open the bucket and download a `.db.gz` file.
2. Copy it to a machine with Docker.
3. Run `sudo bash scripts/restore_test.sh <file>`.

### Measured result (2026-12-28)

| Item | Value |
| --- | --- |
| Database size | 73 MB |
| Compressed backup | 13.09 MiB |
| Rows expected / restored | 228,221 / 228,221 |
| Integrity check | ok |
| Script run time (includes pulling the image) | 14 seconds |
| Total: start of download to verified restore | 3 minutes 20 seconds |

The total was done by hand (console download, `scp`, script). It does not include rebuilding a VM, or stopping and starting the live app.

## Real recovery (replaces the live database)

**These steps have not been run.** Read all of them first. Run them on the VM, in the repo folder.

1. Download the backup you want to the VM and check it. Stop if this prints an error.

       gzip -t BACKUP.db.gz

2. Stop the backup timer and the app.

       sudo systemctl stop fifa-backup.timer
       sudo docker compose stop api

3. Confirm the live volume exists. Stop if this prints an error, because a wrong name in step 5 would silently create a new empty volume.

       sudo docker volume inspect fifa-mispricing-tracker_tracker-data

4. Save the current data, even if it looks broken.

       sudo docker compose cp api:/data ~/before-restore-data

5. **Overwrites the live database.**

       gunzip -c BACKUP.db.gz | sudo docker run --rm -i --network none -v fifa-mispricing-tracker_tracker-data:/data python:3.12-slim sh -c 'cat > /data/restoring.db && rm -f /data/fifa_tracker.db-wal /data/fifa_tracker.db-shm && mv /data/restoring.db /data/fifa_tracker.db && chown 10001:10001 /data/fifa_tracker.db'

6. Start the app and check it. The app switches the database back to WAL mode by itself.

       sudo docker compose start api
       curl -s http://127.0.0.1:8000/status

7. Set the row count to the number in the backup's file name, then restart the timer. Without this, the next backup may refuse to run.

       echo ROWS | sudo tee /var/backups/fifa-tracker/last_row_count
       sudo systemctl start fifa-backup.timer

### If the VM is gone

Also not tested. On a new VM: install Docker, clone the repo, recreate `.env` from its secure note, then run `sudo docker compose build` and `sudo docker compose create`. This creates the volume without starting the app. Then follow steps 1, 5 and 6. After that, recreate `/etc/fifa-backup.env` (mode 600) and the two tunnel files from their notes, install `cloudflared` as a service using `/etc/cloudflared/config.yml`, and install the files in `deploy/`.
