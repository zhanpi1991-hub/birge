# Deployment guide

**Status: nothing has been deployed.** For the free-tier public *demo* (Vercel + Render + Supabase, synthetic data) see [DEPLOY_DEMO.md](DEPLOY_DEMO.md). This describes how the app is designed to run and what a deployment must configure. It was written from the code and verified only on a developer machine (Windows, SQLite). PostgreSQL, HTTPS termination and a real reverse proxy have **not** been tested. Run only synthetic data until the items in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) and a security/legal review are addressed.

## Topology
Browser → Next.js (port 3000) → `/api/*` rewritten to FastAPI (port 8000, `next.config.ts`). The browser only talks to the Next.js origin, so the session cookie is same-origin. Keep the API port private (bind it to loopback or a private network); expose only the web server, over HTTPS.

## Backend environment (`backend/.env`, never committed)
| Variable | Production requirement |
|---|---|
| `BIRGE_ENVIRONMENT` | `production`. Disables OpenAPI docs and turns on the start-up checks below. |
| `BIRGE_SECRET_KEY` | Random, at least 32 characters (`python -c "import secrets; print(secrets.token_urlsafe(48))"`). The app refuses to start otherwise. Changing it logs everyone out. |
| `BIRGE_COOKIE_SECURE` | `true` (required; the app refuses to start otherwise). Serve over HTTPS. |
| `BIRGE_CORS_ORIGINS` | Comma-separated list including your public origin, e.g. `https://birge.example.org`. State-changing requests whose `Origin` is not listed get 403. |
| `BIRGE_TRUSTED_PROXIES` | Peers whose `X-Forwarded-For` is trusted for login throttling. Default `127.0.0.1,::1` (the Next.js server on the same host). Assumes **exactly one** trusted proxy hop; the rightmost entry is used. If another proxy sits in front of Next.js, throttling will key on that proxy until this is adapted. |
| `BIRGE_DATABASE_URL` | SQLite default for development. A PostgreSQL URL is supported by the code but **unverified**. |
| `BIRGE_ACCESS_TOKEN_MINUTES` | Session lifetime, default 480. |

## Steps (from `backend/`)
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\alembic upgrade head          # creates/upgrades the schema (currently revision 0002)
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Then, from `frontend/`: `npm ci`, `npm run build`, `npm run start`.

**Do not run `app.seed` on a real deployment.** It refuses to run when `BIRGE_ENVIRONMENT=production` because it creates accounts with a published demo password; `--reset` additionally deletes all data and asks you to type `RESET`.

## First administrator (one-time bootstrap)
A fresh production database has no users, and the API cannot create an admin (`POST /users` creates only specialists and parents, and needs an admin to call it). Use the command-line tool `app.bootstrap_admin`. It is not an HTTP endpoint, and it never imports `app.main` or `app.seed`. Render Free has no shell, so run it from your own machine against the production database.

1. Migrate first (`alembic upgrade head`). The tool never migrates and refuses unless the schema is exactly at the head.
2. In a terminal, set the environment for this one command only (do not put the database password on the command line or in a file you commit): `BIRGE_ENVIRONMENT=production`, `BIRGE_SECRET_KEY` (32+ characters), `BIRGE_COOKIE_SECURE=true`, and `BIRGE_DATABASE_URL` (PostgreSQL only).
3. Check without changing anything:
   ```powershell
   python -m app.bootstrap_admin --email you@example.org --full-name "Your Name" --organization-name "Your Organization" --confirm-database <database name> --dry-run
   ```
4. Run it without `--dry-run`. You are asked for the password twice (not shown; at least 12 characters). It cannot be given as an argument, an environment variable or standard input.
5. Sign in with the new account and store the password in a password manager.

It refuses, and writes nothing, unless: the environment is `production` with valid production settings (the same checks as the API start-up guard); the database is PostgreSQL with a name that does not look like a demo database; you typed the database name correctly; the schema is at the Alembic head; and the database is completely empty (no users, organizations, children or memberships, no admin, no demo accounts). It then creates one organization, one active admin and one admin membership, and the audit event `admin.bootstrap`, in a single transaction (PostgreSQL advisory lock, preconditions re-checked inside it). It creates no demo accounts or children. Output and the audit event never contain the password, its hash or the database password.

**Recovery.** There is deliberately no way to run it twice. If you made a mistake (wrong e-mail or organization name), recreate the empty schema and migrate again (on a new, empty production database that loses nothing), then run the tool again. **There is no password-reset tool yet**: a lost admin password currently requires direct database access. A separate, guarded reset command is planned and is not part of this change. Not yet verified on Supabase (only a local PostgreSQL 16); re-test through the Supabase session pooler (port 5432) first.

## Migrations
`alembic upgrade head` is the only supported way to change the schema. Revision 0002 adds a unique index allowing one active plan per case; it stops with a clear message if a case already has two active plans (set all but one to `on_hold` or `archived` and re-run). Back up the database before upgrading. Downgrade to `0001` was exercised on SQLite only.

## Pre-flight checklist
- [ ] HTTPS in front of Next.js; API not reachable from outside.
- [ ] First administrator created with `app.bootstrap_admin` (above); no demo accounts in the database.
- [ ] `.env` present on the server only; secret generated for this environment.
- [ ] `BIRGE_CORS_ORIGINS` contains the public origin.
- [ ] A backup and restore procedure exists for the database (none is provided).
- [ ] You understand there is no CSP/HSTS header from the app (set HSTS at the proxy), no per-session revocation, and per-process in-memory login throttling (run a single API process or accept per-process counters).
- [ ] No real children's data until legal basis, retention and an independent security review exist.

## Upgrading an existing database from revision 0002 to 0006 (backup, rehearsal, migrate, restore)

Migrations 0003–0006 are additive (new tables and columns; no data is dropped or rewritten). The development database `backend/birge.db` is still at **0002**; this procedure has been **rehearsed only on copies**, never on the original (see the QA report for the exact output). SQLite only; PostgreSQL is untested.

**A. Rehearse on a copy (safe, repeatable).** The script opens the source read-only, makes a backup with SQLite's online-backup API, migrates a copy, runs `alembic check`, `integrity_check` and `foreign_key_check`, confirms no existing rows were lost, does a downgrade/upgrade round trip, proves a restore returns the old revision, and migrates a fresh database:
```powershell
backend\.venv\Scripts\python scripts\migration_rehearsal.py backend\birge.db $env:TEMP\birge-rehearsal
```
Do not continue unless it prints `ALL CHECKS PASSED`.

**B. Real upgrade (only when you intend to).**
1. Stop every process that uses the database (API, demo scripts, any `uvicorn`).
2. Backup, from `backend\`:
```powershell
New-Item -ItemType Directory -Force ..\backups | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
.venv\Scripts\python -c "import sqlite3,sys; s=sqlite3.connect('birge.db'); d=sqlite3.connect(r'..\backups\birge-$stamp.db'); s.backup(d); d.close(); s.close()"
Get-FileHash ..\backups\birge-$stamp.db -Algorithm SHA256
```
3. Verify the backup: `sqlite3`-free check with `.venv\Scripts\python -c "import sqlite3; print(sqlite3.connect(r'..\backups\birge-<stamp>.db').execute('pragma integrity_check').fetchall())"` must print `[('ok',)]`.
4. Migrate: `.venv\Scripts\alembic current` (expect `0002`), then `.venv\Scripts\alembic upgrade head`, then `.venv\Scripts\alembic current` (expect `0006 (head)`) and `.venv\Scripts\alembic check`.
5. Verify: `pragma integrity_check` and `pragma foreign_key_check` (empty), start the API, sign in, open a case. Keep the backup until you are satisfied.

**C. Restore (if anything is wrong).** Stop the API, keep the failed file for diagnosis (`Rename-Item birge.db birge-failed-$stamp.db`), copy `..\backups\birge-<stamp>.db` to `birge.db`, run `alembic current` (expect `0002`) and start the previous release. Do not run `alembic downgrade` on production data unless you have tested it on a copy; restoring the backup is the supported rollback.
