# Deployment

**Status: not deployed.** Deploying needs a hosting account, a domain and a decision on cost, which are the owner's to make. What exists: container images and a compose file that start the whole application, CI that builds them, and this guide. The application has run only on a developer laptop.

## What must run
| Part | How | Size to plan for |
|---|---|---|
| PostgreSQL 16 with pgvector | `docker compose --profile db up -d`, or a managed PostgreSQL that offers the `vector` extension | database is about 12 GB today (1.3 million ads, 53 thousand indexed documents, vectors); allow 25 GB |
| API | image `infrastructure/docker/api/Dockerfile` | 3 GB of memory (it holds a model and a matching pool: measured 1.4 GB resident after the first recommendation); 2 CPU cores |
| Web | image `infrastructure/docker/web/Dockerfile` | 512 MB |
| Models and reports | mounted read-only from `data/ml` and `reports` | a few hundred MB |

Not needed: Redis, Kafka, Spark (rate limits are in Postgres, caches on disk, one API process).

## Environment (all secrets stay out of images and out of git)
| Variable | Meaning |
|---|---|
| `POSTGRES_PASSWORD`, `DATABASE_URL` | database access |
| `RESUME_KEY` | Fernet key that encrypts resumes. Generate: `python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"`. Losing it loses every stored resume. |
| `APP_ENV=production` | Secure cookies, no one-time tokens in responses |
| `METRICS_TOKEN` | bearer token for `/metrics` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `APP_BASE_URL` | email for verification and password reset. Without `SMTP_HOST`, **in production nobody can verify an email or reset a password** (the tokens are not shown), so configure it before real users. |
| `PREWARM_COUNTRIES` | matching pools loaded at start |

## Option A: one virtual machine (simplest)
1. A Linux VM with 4 GB of memory or more, Docker, and a domain pointing at it.
2. Copy the repository (or pull the images from GitHub Container Registry: tag `v1.0.0` runs `release.yml`).
3. Put the values above in `.env`; `docker compose --profile app up -d --build`; then `docker compose --profile app run --rm api alembic upgrade head`.
4. Restore the data: `pg_restore` of a dump taken from the development database (`pg_dump -Fc -U careerpulse careerpulse > careerpulse.dump`); copy `data/ml` and `reports` next to the compose file.
5. HTTPS in front: Caddy is the least work. A two-line `Caddyfile`: `example.com { reverse_proxy 127.0.0.1:3000 }`. Only port 443 is open; ports 3000, 8000 and 5433 stay bound to 127.0.0.1 (the compose file already does this). The proxy must pass the real client address in `X-Forwarded-For` (the rate limits use it).
6. Check `/healthz`, `/readyz`, sign up, upload a resume, ask the Copilot a question.

## Option B: split hosting
Web on Vercel or similar (set `API_URL` to the public API address at build time), API on a container host, managed PostgreSQL. Cookies are same-site only through the web app's `/api` forwarding, so the API must stay reachable only by the web app's server, not directly by browsers.

## Backups and restore
- Database: nightly `pg_dump -Fc`; keep 7 daily and 4 weekly; test a restore once (not yet done on this project).
- `RESUME_KEY`: stored separately from the dump.
- Rebuildable without backup: `data/cache`, model files (retrain), vectors (re-index; about 45 minutes).

## Releasing
`git tag v1.0.0 && git push --tags` builds and publishes both images to GitHub Container Registry. The deployment itself (pulling the images on the server) is manual until a hosting target is chosen.

## Before real users (checklist)
- [ ] Email provider configured and tested with a real address
- [ ] HTTPS only; `APP_ENV=production`
- [ ] Postgres container recreated with the 512 MB `shm_size`
- [ ] Backup and a restore test
- [ ] Privacy notice and terms written by someone who can give legal advice (the pages state what the code does; they are not legal text)
- [ ] The data sources' permission status re-checked (`configs/sources.yaml`: 3 sources are blocked, 2 pending)
