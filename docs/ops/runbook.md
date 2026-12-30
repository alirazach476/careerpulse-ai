# Runbook

## Start and stop (development, Windows)
```
docker compose --profile db up -d                     # PostgreSQL (127.0.0.1:5433)
.venv\Scripts\python -m alembic upgrade head          # database changes (head is 0009)
.venv\Scripts\python -m uvicorn apps.backend.app.main:app --host 127.0.0.1 --port 8000
cd apps\frontend && npm run build && npm run start    # web on http://127.0.0.1:3000
```
Everything in containers instead: `docker compose --profile app up -d --build`, then once `docker compose --profile app run --rm api alembic upgrade head`.

## Health
- `GET /healthz` the process is up. `GET /readyz` the report tables answer. `GET /metrics` Prometheus text (administrator session or `Authorization: Bearer $METRICS_TOKEN`).
- Admin page: pipelines, models, drift, data quality, audit log.
- Alert rules: `configs/ops/alerts.yml` (5xx rate, p95 latency, database down, data older than 48 h, restart).

## Common problems
| Symptom | Likely cause | What to do |
|---|---|---|
| Every page shows "database is not reachable" (503) | Docker Desktop or the Postgres container stopped (it happened once when memory ran out) | start Docker Desktop, then `docker start careerpulse-postgres` |
| Search returns 503 with `DiskFull` in the log | the container's shared-memory area is full (`could not resize shared memory segment`) | recreate the container with the compose file (`shm_size: 512mb`); searches are already limited to 3 at a time |
| First recommendation for a country takes a minute | the matching pool is being loaded | wait; it is cached for 12 hours in `data/cache`; set `PREWARM_COUNTRIES` |
| Forms on the web app do nothing after a rebuild | an old `next start` process still holds port 3000 and serves files that no longer exist | kill the process listening on 3000, start again |
| "Too many requests" at login | 10 tries per minute per address | wait a minute |
| A user locked out | 5 wrong passwords = 15 minutes | wait, or `UPDATE app.account SET failed_logins=0, locked_until=NULL WHERE email=...` |

## Routine tasks
- First administrator: register in the app, then `python -m apps.backend.app.cli make-admin you@example.com`.
- Delete a user's data: they can do it on the Account page; administrators can disable accounts on the admin page.
- Backups: see `docs/ops/deployment.md` (`pg_dump`); resume files are encrypted with `RESUME_KEY`: **a backup without the key cannot be read, and losing the key loses every stored resume**. Keep the key somewhere separate from the database backup.
- Rotate `RESUME_KEY`: not supported by the code (it would need a re-encryption script); until then treat the key as permanent.
- Re-measure: `python scripts/ops/benchmark.py http://127.0.0.1:8001` (start that API with `RATE_LIMIT_DEFAULT=100000`).
