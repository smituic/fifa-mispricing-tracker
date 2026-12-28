# Runbook

What to do when something breaks. Restoring the database is in [restore.md](restore.md).

"VM SSH" commands run on the server. "Mac" commands run on a laptop. The read-only commands were run on 2026-12-28. Commands under **(changes things)** were not run while writing this.

## Read first

- **Never** run `docker compose down -v`. It deletes all stored history.
- Do not start the old `fifa-backend` systemd service. It does not use the Docker database.
- Starting, restarting or redeploying the app runs a snapshot cycle, which spends 1 Odds API credit per live sport. Check credits first.
- `docker compose restart` does not reload `.env`. Use `docker compose up -d`.
- Do not post `cloudflared` logs publicly. They contain the tunnel ID and IP addresses.

## Basic check

VM SSH

```
cd ~/fifa-mispricing-tracker
sudo docker compose ps
curl -s -m 10 http://127.0.0.1:8000/health; echo
curl -s -m 10 http://127.0.0.1:8000/status; echo
sudo docker compose logs -t --since 6h api | grep -E "Cycle stats|Healthcheck|FAILED \(|cycle failed|analysis error|outcomes matched|Traceback" | tail -20
```

Healthy: the container is `Up`, health is `{"status":"ok"}`, every sport has `"healthy":true`, and the log shows `Healthcheck ping sent: success` about every 2 hours.

Odds API credits left (free to check, one line per live sport):

VM SSH

```
cd ~/fifa-mispricing-tracker
sudo docker compose exec -T api python -c "import httpx; from app.core.config import SPORTS_CONFIG, get_odds_api_key; [print(s, r.status_code, r.headers.get('x-requests-remaining')) for s, c in SPORTS_CONFIG.items() if c['status'] == 'live' for r in [httpx.get('https://api.the-odds-api.com/v4/sports/', headers={'x-api-key': get_odds_api_key(s)}, timeout=10)]]"
```

## 1. Snapshot check sends a fail ping

**Means:** the app is running, but a live sport had a bad cycle.

**Check:** run the basic check. Find the sport with `"healthy":false` and see which number is wrong.

| In `last_cycle` | Likely cause | What to do |
| --- | --- | --- |
| `api_errors` above 0 | Odds API call failed. If the sport's key was out of credits, the spare key failed too, or there is no separate spare | Check credits. At 0, see "Out of credits" below. With credits left, check the key in `.env`, or wait one cycle |
| `crashed` true | The cycle threw an error, for example from Kalshi | Read the `Snapshot cycle failed` log line. Wait one cycle |
| `match_errors` above 0 | A match could not be processed | Run the command below. An unknown team code needs a code change |
| `matches_without_rows` above 0 | Names do not match, as in the [`Reg Time:` incident](postmortems/2026-07-15-knockout-data-loss.md) | The `outcomes matched` log line shows both names. Fix in code |
| Events found, 0 rows, no errors | Sportsbooks may not have posted odds yet, or matching is broken | Read the log before changing anything |

VM SSH

```
cd ~/fifa-mispricing-tracker
sudo docker compose logs -t --since 6h api | grep -E "parse failed|unknown code|Could not resolve|analysis error" | tail -20
```

**Out of credits:** credits reset on the 1st of the month. When a sport's own key runs out, the app retries once with the spare key, `ODDS_API_KEY`. If that works, the cycle is healthy and `last_cycle` shows `"used_spare_key":true`. Every call tries the sport's own key first, so it switches back by itself after the reset. There is nothing to undo in `.env`.

All sports share the one spare key. Check its credits (free to check, prints only the usage headers):

VM SSH

```
cd ~/fifa-mispricing-tracker
sudo docker compose exec -T api python -c "import httpx; from app.core.config import settings; r = httpx.get('https://api.the-odds-api.com/v4/sports/', headers={'x-api-key': settings.ODDS_API_KEY}, timeout=10); print({k: v for k, v in r.headers.items() if k.startswith('x-requests')})"
```

`{}` means the response had no usage headers, for example because the key was rejected.

If the spare is empty too **(changes things):** wait for the reset, or put a key that has credits in `.env` and run `sudo docker compose up -d`.

**Fix (changes things):** for a code fix, merge a PR with a test, then deploy.

VM SSH

```
cd ~/fifa-mispricing-tracker
git pull
sudo docker compose up -d --build
```

**Confirm:** `/status` shows healthy and the check turns up after the next cycle. While one sport stays failed, the check stays down and will not report new failures, so read `/status` by hand.

## 2. Snapshot check gets no ping

**Means:** nothing reported for 2 hours 30 minutes. The server, container or snapshot loop may be down, or the ping cannot get out.

**Check:** if SSH fails, look at the instance in the Oracle Cloud Console. Otherwise run the basic check, then:

VM SSH

```
df -h /
free -m
```

**Fix (changes things):**

| What you see | Fix |
| --- | --- |
| Server not responding | Reboot it from the console, then run the basic check |
| Container not `Up` | `sudo docker compose up -d`. If it stops again, read `sudo docker compose logs --tail 50 api` |
| `ping skipped` or `not accepted` in the log | Correct the ping URL in `.env` (saved copy in the password manager), then `sudo docker compose up -d` |
| `ping failed` in the log | Network or Healthchecks problem. Wait one cycle |
| App up, but `finished_at` over 2.5 hours old | `sudo docker compose restart api` |
| Disk full | Find what is using it before deleting anything |

**Confirm:** the log shows `Healthcheck ping sent: success` and the check turns up.

## 3. `fifa-backup` fails or gets no ping

**Means:** the 09:00 UTC backup did not finish. The site is unaffected, but newer data has no copy off the server.

**Check:**

VM SSH

```
systemctl list-timers fifa-backup.timer --no-pager
systemctl is-failed fifa-backup.service
sudo journalctl -u fifa-backup -n 20 --no-pager
sudo cat /var/backups/fifa-tracker/last_row_count
sudo ls -lh /var/backups/fifa-tracker
```

Healthy: `inactive`, an `Uploaded:` line, and only `last_row_count` in the folder.

**Fix (changes things):**

| What you see | Fix |
| --- | --- |
| `Row count went down` | **Stop.** The database has lost rows. Do not edit the count. Go to [restore.md](restore.md) |
| `integrity_check failed` | The database may be damaged. Go to [restore.md](restore.md) |
| Upload error from `curl` | Check the network and the upload URL in `/etc/fifa-backup.env`. The URL expires 2027-12-28 |
| Container not running | Fix the app first (case 2) |
| Old `.db.gz` files in the folder | Failed uploads leave them behind. Delete by name after a newer backup has uploaded |
| Timer not listed | `sudo systemctl enable --now fifa-backup.timer` |

Then run a backup now: `sudo systemctl start fifa-backup.service`

**Confirm:** the journal shows `Uploaded:` and the check turns up.

## 4. `api.smitp.dev` is unreachable

Nothing alerts on this today.

**Check** the outside first:

Mac

```
curl -s -o /dev/null -w "%{http_code}\n" -m 10 https://api.smitp.dev/health
```

`200` is healthy. `530` usually means the tunnel is not connected. `502` usually means the tunnel cannot reach the app. `000` means no response, so check your own network too.

Then the inside:

VM SSH

```
cd ~/fifa-mispricing-tracker
curl -s -m 10 http://127.0.0.1:8000/health; echo
systemctl is-active cloudflared
sudo docker compose ps
```

**Fix (changes things):**

| What you see | Fix |
| --- | --- |
| Local health fails | `sudo docker compose up -d`, or `sudo docker compose restart api` if already `Up` |
| Local health ok, `cloudflared` not `active` | `sudo systemctl restart cloudflared` |
| Both ok, still unreachable | Read `sudo journalctl -u cloudflared -n 30 --no-pager`, then check Cloudflare's status page and the DNS record |

**Confirm:** the Mac command returns `200`.

## Known gaps

- Partial matching failures still count as healthy.
- A sport with zero events counts as healthy.
- Nothing alerts when the public address is down.
- Website visits also spend Odds API credits, so they can run out early.
- Using the spare Odds API key sends no alert. It shows only in `/status` and the log.
- `/status` covers snapshot cycles only, so it does not show when website visits use the spare key. The log does.
- Failed backup uploads leave files on the server.
- The live recovery and new-server steps in [restore.md](restore.md) are untested.
