# Upgrade notes — November 2026 hardening release

Moved out of the README. Written for the deploy that picked up the
43 commits of this cycle; kept for reference.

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
