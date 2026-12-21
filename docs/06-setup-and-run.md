# 06 · Setup and run

Tested on Ubuntu 24.04 with Python 3.12, PostgreSQL 19 (local, no Docker) and `uv`.

## 1. Dependencies
```bash
make setup          # uv sync --extra dev && playwright install chromium
```
Without `uv` (plain pip): `pip install -r requirements.txt && playwright install chromium`.
`requirements.txt` is generated from `uv.lock`; regenerate it after changing `pyproject.toml`:
`uv export --no-hashes --no-emit-project --no-dev -o requirements.txt`.

## 2. Database (once)
```bash
sudo -u postgres psql -f scripts/create_db.sql
```
Creates role `prospect` / password `prospect` and database `prospect` on the default port 5432.
Change the password in production and in `DATABASE_URL`.

## 3. Configuration
```bash
cp .env.example .env
```
Minimum: `SECRET_KEY` (long random string; the web app refuses to start with the example value), `DATABASE_URL`, `BOT_CONTACT_URL` (a page that explains the bot).
Optional keys unlock more: `ANTHROPIC_API_KEY` (LLM extraction), `SERPER_API_KEY` or `GOOGLE_PLACES_API_KEY`
(discovery by search), `ZEROBOUNCE_API_KEY` (email status `valid`), `SMTP_*` (reset emails).

## 4. Tables and first user
```bash
make migrate
uv run python scripts/create_user.py you@company.com "Your Name"
```

## 5. Run
```bash
make run      # web app at http://localhost:8000
make worker   # second terminal: processes discover / profile / finish_run jobs
```

## 6. First run
Sign in → Find & Profile → fill the target market. With no search keys, paste or upload a domain list.
Click **Find companies**. The stat cards refresh every 4 s while the worker processes companies. Each
row shows the contact and the AI score as soon as it is audited; click a score for the full audit.
Export with the CSV / Excel buttons.

## Tests
```bash
make test   # no network, no database
```

## Production notes
- Run uvicorn behind a TLS-terminating proxy; set `BASE_URL` to the public URL (used in reset links).
- One worker is enough for a pilot; `jobs` uses `SELECT … FOR UPDATE SKIP LOCKED`, so more workers can be
  started later without code changes.
- Snapshots store full HTML; expect roughly 0.5–2 MB per company. Add retention when volumes grow.
