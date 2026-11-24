# API_Porrazirauki

Flask-RESTful backend for the Porrazirauki fantasy-cycling app. Serves
league, standings, lineup, question, penalty and admin endpoints,
backed by MySQL and Firebase Authentication. Scrapes result data from
procyclingstats.com.

---

## Requirements

- Python **3.10+** (the codebase uses `list[...]`, `dict[...]`, and
  PEP-604 generics natively)
- MySQL **5.7+** or **8.0+** (the index migration uses
  `information_schema.statistics` which is present in both)
- A Firebase Admin service-account JSON (for auth token verification)
- A gunicorn-friendly runtime (the project ships `gunicorn.conf.py`)

---

## Local setup

```bash
# 1. Clone and enter the repo
git clone git@github.com:ibairos/API_Porrazirauki.git
cd API_Porrazirauki

# 2. Create a virtualenv
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy the env template and fill it in
cp .env.example .env
$EDITOR .env

# 5. Drop the Firebase Admin cert somewhere the process can read
cp /path/to/firebase-admin.json ./auth.json
# or point FIREBASE_CERT at an absolute path in .env

# 6. Bootstrap the schema (once per fresh DB)
mysql -u<user> -p <db> < create_tables.sql
mysql -u<user> -p <db> < migrations/001_indexes.sql
```

### Run

```bash
# Dev mode (single process, auto-reload via Flask-CLI)
FLASK_ENV=development FLASK_APP=pz gunicorn -c gunicorn.conf.py pz:app

# Prod mode (gunicorn with the shipped config)
gunicorn -c gunicorn.conf.py pz:app
```

Server binds to `0.0.0.0:5050` by default; put a reverse proxy
(nginx/Caddy) in front for TLS.

### Running tests

```bash
pip install -r requirements-dev.txt
pytest
```

The suite needs no database, network, Firebase credentials or `.env`. It
covers the scoring path: the ideal-team knapsack (checked against brute
force on random inputs), stage classification, result validation, and the
guard that stops an empty scrape from wiping a stage. Repositories are
replaced with autospec mocks, and any attempt to open a MySQL or network
connection fails the test. CI runs it on Python 3.10 and 3.12 for every
push and pull request (`.github/workflows/tests.yml`).

---

## Configuration

All configuration is via environment variables (`.env` is loaded at
import time — see [`.env.example`](.env.example) for the authoritative
list).

| Variable        | Required          | Default                   | Purpose                                                                    |
|-----------------|-------------------|---------------------------|----------------------------------------------------------------------------|
| `SECRET_KEY`    | **yes (prod)**    | dev-only fallback         | Flask session signer. App refuses to boot without it unless `FLASK_ENV` is a dev value. |
| `DB_HOST`       | **yes**           | —                         | MySQL host                                                                 |
| `DB_USER`       | **yes**           | —                         | MySQL user                                                                 |
| `DB_PWD`        | **yes**           | —                         | MySQL password                                                             |
| `DB_NAME`       | **yes**           | —                         | MySQL database name                                                        |
| `DB_CHARSET`    | no                | `utf8mb4` (recommended)   | MySQL charset                                                              |
| `FIREBASE_CERT` | no                | `<repo_root>/auth.json`   | Absolute path to Firebase Admin service-account JSON                       |
| `CORS_ORIGINS`  | no                | `*`                       | `*` for permissive; comma-separated list of origins to restrict. Empty list is rejected at startup. |
| `HOME_FOLDER`   | no                | repo root                 | Project root override (rarely needed)                                      |
| `FLASK_ENV`     | no                | empty (prod)              | Set to `development`/`dev`/`local`/`test`/`testing` to allow the dev-only `SECRET_KEY` fallback. |

---

## Database schema & migrations

| File                            | Purpose                                                                 |
|---------------------------------|-------------------------------------------------------------------------|
| `create_tables.sql`             | Creates all base tables. Safe to run against an empty DB.               |
| `migrations/001_indexes.sql`    | Adds hot-path indexes (PERF-009). Idempotent via a stored-procedure guard. |

### Applying migrations

```bash
# Fresh install
mysql -u<user> -p <db> < create_tables.sql
mysql -u<user> -p <db> < migrations/001_indexes.sql

# Existing deployment (only the indexes are new)
mysql -u<user> -p <db> < migrations/001_indexes.sql
```

Re-running a migration is a no-op — the stored procedure checks
`information_schema.statistics` before each `CREATE INDEX`.

`CREATE INDEX IF NOT EXISTS` is **not** supported by MySQL (it is
MariaDB/Postgres syntax), which is why we use the procedure pattern.

---

## Architecture notes

- **Per-request DB connections.** `DBAdapter().connection` returns a
  connection from a process-wide `PooledDB` pool, scoped to the
  current Flask request via `flask.g`. All repositories inside a
  single request share one connection (and therefore one transaction
  boundary). Teardown rolls back and returns the connection to the
  pool. Outside a Flask request context, a fresh unpooled connection
  is opened as a fallback.

- **Centralised error handling.** Any subclass of
  `app.database.repository.exception.APIException` raised anywhere in
  the stack is translated to a JSON error response by the
  `@app.errorhandler(APIException)` registered in `app/__init__.py`;
  endpoints do not need per-error try/except chains.

- **Point scraping.** `PointUpdater` funnels PCS results through
  batch rider-name resolution (`get_rider_ids_from_names`) before
  writing to the `points` table. Unknown names raise
  `RiderNotFoundException` so the scrape aborts rather than silently
  dropping points.

- **Points writes are all-or-nothing.** The scraper reports upstream
  trouble (404, timeout, rate limit, changed markup) as an empty row
  list, so `PointUpdater.validate_results` checks every classification
  before anything is written: each must cover its points slots exactly
  once (positions a clean `1..N`, no gaps, duplicates or `999`
  sentinels), or the run aborts with
  `IncompleteResultsException` (502). The writes then run inside a
  single `db_adapter.transaction()` — points, `rider_inscriptions.points`,
  the ideal team and `competitions.last_stage` all land together or not
  at all. Repositories inside such a block commit via
  `db_adapter.commit(connection)`, which no-ops until the outermost
  block exits; any method added to the block must do the same or it
  will commit the partial transaction.

- **Points writes are idempotent.** `PUT /points/<comp>/<stage>` takes a
  `FOR UPDATE` lock on the competition row and clears that stage's
  points before re-inserting, so retrying a failed run replaces the
  stage instead of doubling it.

- **Standings pipeline.** `/standings` and (by extension) `/palmares`
  are now powered by three aggregate queries regardless of league
  size, replacing the prior O(users × 3) round-trip pattern.

---

## Pre-deployment checklist

Use this the first time you deploy (or after pulling these 43
commits for the first time).

### Code & config

- [ ] `git pull` the latest `master`
- [ ] `pip install -r requirements.txt` (new deps this cycle:
      `DBUtils`, `crochet`; removed: `Flask-SSLify`, `supervisor`,
      `selenium`, `pyvirtualdisplay`, `numpy`, `pandas`, `dill`,
      `Deprecated`)
- [ ] Populate `.env` with all required vars from `.env.example`
- [ ] Set `SECRET_KEY` to a real random string in prod (≥ 32 bytes)
- [ ] Set `CORS_ORIGINS` to the real frontend origin(s); keep `*`
      only in dev
- [ ] Verify `FIREBASE_CERT` points at a readable JSON file (or drop
      `auth.json` at the repo root)
- [ ] Confirm `FLASK_ENV` is **unset** in prod so the SECRET_KEY
      fallback is disabled

### Database

- [ ] Back up the MySQL database before touching anything
- [ ] Apply `migrations/001_indexes.sql` (new indexes for PERF-001,
      -003, -004, -007, -008, -009)
  ```bash
  mysql -u<user> -p <db> < migrations/001_indexes.sql
  ```
- [ ] Verify the indexes landed:
  ```sql
  SELECT table_name, index_name
  FROM information_schema.statistics
  WHERE table_schema = DATABASE()
    AND index_name LIKE 'idx_%'
  ORDER BY table_name, index_name;
  ```
  You should see 16 `idx_*` rows.
- [ ] Confirm MySQL `max_connections` is comfortably higher than the
      gunicorn worker count × `maxconnections=20` (see
      `app/database/db_adapter.py`). With 3 workers the cap is 60
      concurrent connections per instance.

### Runtime

- [ ] Smoke-test `GET /standings/<comp>/<league>` on a representative
      league; the response shape is unchanged but
      `answered_questions` may now return `false` for users who have
      not submitted any question answer (see "Behaviour changes" below).
- [ ] Smoke-test `POST /leagues/memberships` with:
  - a valid private-league password → `200 OK`
  - a missing password → `400` with
    `{"description": "Password is required for private leagues"}`
  - a wrong password → `401` with `{"description": "Wrong password"}`
- [ ] Hit `POST /points/<comp>/<stage>` for a completed stage and
      confirm rider points are recomputed (no 500s from
      `MySQL server has gone away` or connection exhaustion).
- [ ] Tail the log:
      `tail -f /var/log/gunicorn/*.log` — no unhandled
      `TypeError` / `KeyError` from the recent bug fixes should
      appear.

### Behaviour changes to communicate to clients

1. **`answered_questions` in standings** (`FIX-002`). Previously
   always `true`; now `true` only when the user actually submitted at
   least one question answer for that competition. Update mobile
   client expectations accordingly.
2. **Private league join errors** are now distinct:
   - `400` for a missing password (new `MissingPasswordException`)
   - `401` for a wrong password (`WrongPasswordException`)
3. **CORS** now defaults to `*` but will honor `CORS_ORIGINS` when
   set. An empty-list misconfiguration aborts startup instead of
   bricking every cross-origin call.
4. **`PUT /points/<comp>/<stage>` is atomic and idempotent.** It either
   applies everything (points, rider totals, ideal team, `last_stage`)
   or nothing, and re-running a stage replaces its points instead of
   adding to them. A previously "successful" run that quietly skipped a
   classification (most often stage-GC or the final GC/teams blocks
   after a PCS hiccup) now returns **502** naming the classification and
   the row counts, with nothing written — retry it once PCS is healthy.
   Two more cases that used to pass silently now also 502/400: a
   duplicated or gapped position list, and a rider in the results with
   no inscription in that competition.
   `isTTT` is now optional in the body (defaults to `false`) instead of
   raising a 500 when omitted, and `{"allowPartialResults": true}`
   accepts a classification that is legitimately short (or skips one
   that scraped nothing) for the rare stage where the strict check is
   wrong. A run that scrapes *no* points at all always fails, even with
   that flag, so it can never wipe a stage — use
   `DELETE /points/<comp>/<stage>` for that.

### Rollback

If anything goes wrong:

1. `git reset --hard <previous_deploy_sha>` on the server
2. `pip install -r requirements.txt` (reverts package set)
3. The indexes introduced by `migrations/001_indexes.sql` are safe
   to leave in place even on the old code path — they're additive.
   If you really need to drop them:
   ```sql
   DROP INDEX idx_users_uid ON users;
   -- ...for each of the 16 idx_* indexes
   ```

---

## Useful links

- [Deploying Flask with gunicorn + supervisor + nginx](https://thucnc.medium.com/deploy-a-python-flask-restful-api-app-with-gunicorn-supervisor-and-nginx-62b20d62691f)
- [Running Flask over HTTPS](https://blog.miguelgrinberg.com/post/running-your-flask-application-over-https)
