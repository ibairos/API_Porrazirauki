# API_Porrazirauki

The backend for [Porra Zirauki](https://porrazirauki.ddns.net), a
fantasy-cycling prediction league. Before a race, players pick riders within
a budget, one of them as captain, and answer prediction questions: 12 riders
and 150 million in the grand tours, 8 and 100 in the shorter races. This API
stores lineups and leagues, reads the results from the races' own sites, turns
them into points and serves standings.

- **Who uses it:** a group of friends and friends of friends. It has run every
  season since 2019, with a few hundred registered players and 50–100 active
  each season. It has never been advertised.
- **Frontend:** [porrazirauki-react](https://github.com/ibairos/porrazirauki-react)
  (React + TypeScript).
- **Stack:** Python, Flask, MySQL (PyMySQL + DBUtils pool), Firebase
  Admin for auth, gunicorn behind nginx on a Raspberry Pi. pytest suite in CI.

## Architecture

```mermaid
flowchart LR
    W[React app] -->|REST + x-auth-token| G[gunicorn / Flask]
    G --> R[Repositories]
    R --> M[(MySQL)]
    G -->|verify ID token at sign-in| F[Firebase Auth]
    Admin[Admin: score a stage] -->|PUT /points/comp/stage| G
    G --> U[PointUpdater]
    U -->|official| O["Each race's own site"]
    U -->|alternate| P[CQ Ranking + Wikipedia]
    U -->|validate, then one transaction| M
```

- `app/endpoints/`: one class per area (leagues, lineups, questions, points,
  standings, admin tools), a Flask `MethodView` with a function per HTTP
  method. `__init__.py` has the list of addresses.
- `app/database/repository/`: SQL access, one repository per table group,
  sharing one pooled connection per request.
- `app/results/`: where results come from, one class per site, and how the
  names they use are matched with the game's riders.
- `app/season/`: the command that brings in the teams and riders of a season.
- `app/common/rules.py`: team size, budget and points of each kind of race.
- `app/helper/point_updater.py`: the scoring pipeline. It reads a stage,
  validates every classification, then writes points, rider totals, the
  ideal team and the competition's last stage in a single transaction.
- `app/utils/ideal.py`: the "ideal team" (best possible lineup in hindsight),
  a 0/1 knapsack with an extra cap on team size.

## What's worth a look

- **Scoring can't half-apply.** A site that is down, has changed or is still
  waiting for riders gives an empty or partial classification. The updater
  rejects anything that doesn't cover every scoring position exactly once, so
  nothing is written and the admin gets a 502 naming what was missing.
  Re-running a stage replaces its points instead of doubling them (row lock
  plus delete-and-insert).
- **It knows when a stage is over.** The official sites publish standings
  while riders are still on the road, and those look perfectly valid. A stage
  only counts when everyone left in the race has finished or abandoned.
- **Tests pin the scoring path.** The knapsack is checked against brute force
  on random inputs, and the updater tests use autospec mocks with network and
  MySQL blocked, so they run anywhere. Writing them surfaced a real bug: the
  optimiser could pick a rider who didn't fit the remaining budget.
- **Standings in three queries** regardless of league size, replacing an
  O(users × 3) round-trip pattern.
- **Races close themselves, with no scheduled job.** A competition is started
  once its start time has passed, and that is worked out every time it is read.

More detail is under [Architecture notes](#architecture-notes) below.

---

## Requirements

- Python **3.9+** (the codebase uses `list[...]` and `dict[...]` natively)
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
cat create_tables.sql migrations/*.sql | mysql -u<user> -p <db>
```

### Run

```bash
# Dev mode: Flask's dev server with auto-reload, on http://127.0.0.1:5000
FLASK_ENV=development FLASK_APP=pz flask run

# Prod mode (gunicorn with the shipped config)
gunicorn -c gunicorn.conf.py pz:app
```

gunicorn binds to `127.0.0.1:5050`; put a reverse proxy (nginx/Caddy) on
the same machine in front for TLS.

### Update it on the Raspberry Pi

supervisor runs `.venv/bin/gunicorn` from this folder. The virtualenv keeps
these libraries apart from the ones the rest of the Pi uses.

```bash
git pull
.venv/bin/pip install -r requirements.txt
# if migrations/ has a new file, run it here: the new code needs it
sudo supervisorctl restart gunicorn
```

### Teams and riders of a new season

```bash
.venv/bin/python -m app.season 2027          # shows what it would do
.venv/bin/python -m app.season 2027 --apply  # does it, all or nothing
```

It takes a couple of minutes and needs no account:

- **Teams**: the WorldTeams and ProTeams of CQ Ranking, which has them months
  before the season, and those of the UCI. A team that keeps its name keeps
  last year's spelling and synonyms.
- **Riders**: the rosters of CQ Ranking, with the country. Names get their
  accents from Wikidata when it has the rider.
- **Photos**: Wikimedia Commons, also for the riders who had one of
  ProCyclingStats, which don't load in other sites any more. About half of
  the riders have one.

Run it again whenever there may be something new: teams complete their rosters
during the winter, and riders move in summer. It only writes what changed
since the last time, and says so when there is nothing.

- **Riders** are known by their number in CQ Ranking, in `riders.cq_id`. Their
  name only counts the first time, for whoever has no number yet, so a name
  that CQ Ranking writes in another way doesn't bring anybody in twice. The
  names in the game are never changed. A new nationality is, except for the
  Basque riders.
- **Teams** are known by their code in CQ Ranking, in `teams.link`. If the
  name changes, the game takes the new one and keeps the old one as a synonym.
- **Nothing is deleted**: a team that isn't in the lists any more is only
  shown. Which team a rider is in isn't written either, as each race says it.

What it can't decide, like two riders for one name or a likely nickname, is
listed at the end and left alone. Add a synonym if it's the same rider, or
create the rider if it isn't, and it won't ask again. Basque riders come as
Spanish or French: mark the new ones in the admin's Basqueness page, where the
newest of each country come first, before any race has them.

### Running tests

```bash
pip install -r requirements-dev.txt
pytest
```

The suite needs no database, network, Firebase credentials or `.env`. It
covers the scoring path: the ideal-team knapsack (checked against brute
force on random inputs), stage classification, result validation, and the
guard that stops empty results from wiping a stage. The results sites are
replaced with small made-up pages, most of them of races that aren't over. So
are the ones with the teams and riders of a season, most of them with doubts.
It also covers what players may submit and see, and whose account a sign-in
opens, through the real Flask routes, and when a race starts by itself.
Repositories are replaced with autospec
mocks, and any attempt to open a MySQL or network connection fails the test.
CI runs the suite on Python 3.9 and 3.12 for every push and pull request
(`.github/workflows/tests.yml`).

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
| `migrations/002_captain.sql`    | Adds the captain to lineups. Idempotent too. Earlier lineups have none.  |
| `migrations/003_start_time_and_sessions.sql` | Adds the start time of a competition and the last visit of a session. Idempotent too. |
| `migrations/004_kinds_of_race.sql` | Adds the kind of race of a competition, its mountain stages and the points of the most combative rider. Idempotent too. Earlier competitions are grand tours. |
| `migrations/005_features.sql` | Adds what each competition has: questions, captain, most combative rider… Idempotent too. Earlier competitions keep what they were played with. |
| `migrations/006_points_updated_at.sql` | Adds when the points of a competition last changed. Idempotent too. Earlier competitions have none. |
| `migrations/007_riders_cq_id.sql` | Adds the number of each rider in CQ Ranking. Idempotent too. The season command fills it in for the riders it finds. |

### Applying migrations

```bash
# Fresh install
cat create_tables.sql migrations/*.sql | mysql -u<user> -p <db>

# Existing deployment (before restarting with the new code)
cat migrations/*.sql | mysql -u<user> -p <db>
```

Re-running a migration is a no-op: a stored procedure checks
`information_schema` before each change.

`CREATE INDEX IF NOT EXISTS` and `ADD COLUMN IF NOT EXISTS` are **not**
supported by MySQL (they are MariaDB syntax), which is why we use the
procedure pattern.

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
  endpoints do not need per-error try/except chains. Next to it, the
  handler of `HTTPException` answers Flask's own errors in JSON too: an
  unknown address (404), a wrong method (405) or a bug (500).

- **One id per request.** It opens every line the app logs and closes the
  one gunicorn writes at the end, so all the lines of a request can be found
  with `grep`. It comes from the `X-Request-ID` header if there is one.

- **Identity comes from the token.** Sign-in and sign-up use the uid in
  the verified Firebase token and ignore the one in the request body.
  After that the token is only a session key, looked up in `user_tokens`.
  A session ends after 90 days without a visit (`last_used`, renewed at
  most once a day), and each sign-in deletes the ones that ended.

- **A competition can start by itself.** `competitions.starts_at` (UTC) is
  optional. `Competition.from_db_object` turns `NOT_STARTED` into `STARTED`
  once it has passed. Everything that asks for a competition goes through
  there, so picks close and become visible at the same moment, and the
  `state` column keeps what the admin chose: moving the start time later
  opens it again. The admin types it in Spanish time. Clients get
  `secondsToStart` for their countdown, because their clock may be wrong.

- **Each kind of race has its own rules** (`app/common/rules.py`), and
  `competitions.kind` says which. The web app shows the ones of `GET /rules`
  and gets the team size and the budget with each competition, so they are
  written only once.

  | | Grand tours | One-week races | One-day races |
  |---|---|---|---|
  | Riders and budget | 12, 150 million | 8, 100 million | 8, 100 million |
  | Stage / race winner | 125 | 80 | 250 |
  | Final overall winner | 500 | 250 | no |
  | Most combative rider of a stage | 25 | 15 | no |
  | Last rider of the final overall | 50 | 25 | no |
  | Each right answer | 50 | 25 | 25 |

  A one-day race is stage 1 of a competition with one stage.

- **Each competition has its own features.** The admin chooses among the
  questions, the captain, the most combative rider, the last rider, the first
  Basque and the jerseys: `competitions.features`, of the list in
  `app/common/rules.py`. NULL means the usual ones of its kind of race: all
  that it can have, except the questions of a one-day race.
  `Competition.rules` are the rules of its kind without the features it
  doesn't have, so whatever reads them needs to know nothing about features.

  They can change during the race. The captain and the questions are worked
  out when the standings are read, so those change at once, and nobody's picks
  are deleted. The other points are saved with each stage, so they change when
  it is scored again.

  `hasQuestions`, in `GET /competitions`, is true once the admin has also
  added the first question. Until then no player is sent to answer them.

- **Questions can be changed until the start**, even with answers from the
  players: `/questions/<comp>/question/<id>`. An answer that is only reworded
  keeps who chose it. Whoever chose one that is deleted has that question to
  answer again. `POST /questions/<comp>/copy` adds the ones of another
  competition. The admin sees how many times each question was answered, never
  what was chosen: the admin plays too. After the start only the right answers
  can be marked, with `POST /answers/<comp>`: as many as are known, and `null`
  takes one back.

- **Game rules are enforced here, not only in the web app.** Lineups and
  answers can only be saved before the start, and other players' picks
  can only be read after it. `app/helper/poll_validator.py` checks that a
  lineup has as many different riders from the competition as its kind of race
  asks for, within budget and one of them as captain if there is one, and
  that answers have one valid pick per question. A save
  replaces the previous picks in one transaction, behind a lock on the
  user's membership.

- **The captain's points are multiplied when they are read**, not when a
  stage is scored: `points` and `rider_inscriptions` belong to all the
  players, and each has their own captain. The multiplier goes from x3 for
  riders under 10 million to x1.15 from 40 on (`app/common/captain.py`),
  because with x2 for everyone a rider over 40 was nearly always the best
  choice.

- **Two free sources of results** (`app/results/`), with no account or key.
  They are read with ordinary requests that say who is asking.

  | | Official (default) | Alternate (`useAlternateSource`) |
  |---|---|---|
  | Tour, Vuelta, Paris-Roubaix, Liège | the feed of their live race page (JSON) | CQ Ranking: stages, final overall, points and mountains |
  | Giro, Milano-Sanremo, Il Lombardia | their standings pages | Wikipedia: overall after each stage, best young rider and team |
  | Itzulia | the files behind its standings page (JSON) | the same two |
  | Ronde van Vlaanderen | CQ Ranking: its own site only has the top 10 | CQ Ranking |
  | Ready | when the last rider is in: minutes after the winner on a flat stage, up to 45 in the mountains. The Itzulia, from half an hour to an hour and a half after the finish | the same evening |
  | Team time trials | Tour and Vuelta | no |

  The code of the competition says which race it is: `OFFICIAL` in
  `app/results/__init__.py` has the known ones, and the year goes after it
  (`paris_roubaix_2027`).

  The jury can still correct a result after the finish, so an hour after the
  winner is a good moment to score. Scoring the stage again replaces it.

  The pages of Milano-Sanremo and Il Lombardia don't say their year. Before
  the race they still have last year's result, so it is compared with the one
  CQ Ranking has of last year and refused if it is the same.

- **The most combative rider never holds a stage back.** A jury chooses the
  rider, and it can take until the next day to be published, so scoring a stage
  also looks for the ones missing from the stages before it. The source is
  the race's own site, and Wikipedia if it doesn't say. The response tells who
  was added (`combative`) and which stages still have nobody
  (`withoutCombative`). `PUT /combative/<comp>/<stage>` sets it by hand.

- **Rider names.** Each site writes them its own way. `RiderFinder` compares
  them without order, case or accents, only with the riders registered in the
  competition, and accepts an extra surname or middle name if that leaves one
  rider. Anything else raises `RiderNotFoundException`, so the run aborts
  rather than silently dropping points. Nicknames ("Eddie" for "Edward") need
  a synonym, once. A rider who races without being in the competition, like a
  last-minute replacement, is recognized by the exact name (or a synonym) if
  it is in `riders`: those points go to nobody, and the response lists the
  name in `notInCompetition`.

- **Points writes are all-or-nothing.** The sources raise when a site
  can't be read or the race isn't over, and
  `PointUpdater.validate_results` checks every classification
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
  `/palmares` also returns every player's position in each finished
  competition. Players with the same points share it, so a tie at the top
  has two winners.

- **Positions by stage.** `/standings/<comp>/<league>/stages` gives each
  player's position and total points after every stage with points. What a
  stage added is the difference with the total before it. Along the way only
  lineups count, because nothing says on which stage a question was decided.
  The last point of a finished competition (stage `0`) is its standings,
  questions and penalties included. The captain's bonus is rounded over the
  stages so far, not stage by stage, so the last one always agrees. While a
  race is on, `/standings` also sends `previousPosition`: the position
  without the last stage.

- **Jerseys.** The same answer says who wears each one
  (`app/helper/jerseys.py`), worked out from those totals and not stored: the
  leader's; the green one, for who does best day after day (25, 20, 16… for the
  ten best of each stage); and the mountains one, for the most points in the
  mountain stages. Nobody wears two. It also says who won the last stage.
  Which ones are mountain stages is read from Wikipedia when the first stage is
  scored (`competitions.mountain_stages`), and the admin can change it.

---

## Release notes

Upgrade notes for the November 2026 hardening release (checklist,
behaviour changes and rollback) are in
[`docs/UPGRADING-2026-11.md`](docs/UPGRADING-2026-11.md).

---

## Useful links

- [Deploying Flask with gunicorn + supervisor + nginx](https://thucnc.medium.com/deploy-a-python-flask-restful-api-app-with-gunicorn-supervisor-and-nginx-62b20d62691f)
- [Running Flask over HTTPS](https://blog.miguelgrinberg.com/post/running-your-flask-application-over-https)
