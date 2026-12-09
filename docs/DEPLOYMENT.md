# Deployment guide

**Status: nothing has been deployed.** This describes how the app is designed to run and what a deployment must configure. It was written from the code and verified only on a developer machine (Windows, SQLite). PostgreSQL, HTTPS termination and a real reverse proxy have **not** been tested. Run only synthetic data until the items in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) and a security/legal review are addressed.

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

Create real users through the application's admin screens. **Do not run `app.seed` on a real deployment.** It refuses to run when `BIRGE_ENVIRONMENT=production` because it creates accounts with a published demo password; `--reset` additionally deletes all data and asks you to type `RESET`.

## Migrations
`alembic upgrade head` is the only supported way to change the schema. Revision 0002 adds a unique index allowing one active plan per case; it stops with a clear message if a case already has two active plans (set all but one to `on_hold` or `archived` and re-run). Back up the database before upgrading. Downgrade to `0001` was exercised on SQLite only.

## Pre-flight checklist
- [ ] HTTPS in front of Next.js; API not reachable from outside.
- [ ] `.env` present on the server only; secret generated for this environment.
- [ ] `BIRGE_CORS_ORIGINS` contains the public origin.
- [ ] A backup and restore procedure exists for the database (none is provided).
- [ ] You understand there is no CSP/HSTS header from the app (set HSTS at the proxy), no per-session revocation, and per-process in-memory login throttling (run a single API process or accept per-process counters).
- [ ] No real children's data until legal basis, retention and an independent security review exist.
