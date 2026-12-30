# ClubMetrics

A Python worker collects EA SPORTS FC 27 Clubs matches, player performances and progression
into PostgreSQL. Further commands classify the stored matches, report what they can support
and test what EA's statistics mean. Nothing scores or ranks players yet. Local backfill and
repeat collection worked for the intended club. A private application shows the archive to its
owner, locally or [on Vercel](docs/deployment.md). Scheduled collection runs as
[a trial](docs/deployment.md#the-trial) until 11 January 2027.

| For | Read |
|---|---|
| Design, constraints and roadmap | [Architecture](ARCHITECTURE.md) |
| Scheduling, hosting, EA access, monitoring, backups | [Operations](docs/operations.md) |
| Test evidence, fixes and launch decisions | [Phase 1 review](docs/phase-1.md) |
| Every statistic, its status and its limits | [Statistical inventory](docs/data-inventory.md) |
| Confirming statistics during your own matches | [In-game procedure](docs/in-game-validation.md) |
| Principles that govern all judging | [Judging Constitution](docs/judging-constitution.md) |
| Approved judging policy, open decisions, prerequisites for scoring | [Methodology](docs/judging-methodology.md) |
| Classification evidence | [Phase 2 findings](docs/phase-2.md) |
| Statistics evidence, readiness for judging | [Phase 2B notes](docs/phase-2b.md) |
| Simulations behind the methodology | [Phase 3A research](docs/phase-3a.md) |
| Evidence still needed, how to collect it | [Phase 3B plan](docs/phase-3b.md) |
| Private descriptive application, setup and limits | [Application](docs/private-app.md) |
| Hosting, logins, environments, deployment checks | [Deployment](docs/deployment.md) |
| Agent instructions and code locations | [AGENTS.md](AGENTS.md) |

## Local setup

Review [EA access](docs/operations.md#ea-access) before any live command, including search.
Run from the repository root with [uv](https://docs.astral.sh/uv/), Python 3.12+ and
PostgreSQL. The examples use Docker Compose for PostgreSQL 16. Skip the Docker commands
if using your own database. Skip the copy step if you already have a private `.env`.

```sh
uv sync --frozen
cp .env.example .env
docker compose up -d db
uv run club-metrics search "Your Club"
```

Replace the example `EA_CLUB_ID` in `.env` with the matching ID.
Check the platform and optionally set `EA_CLUB_NAME` to catch mistakes.
Set `DATABASE_URL` for your database, then run the following.

```sh
uv run alembic upgrade head
uv run club-metrics backfill
uv run club-metrics status
```

Collection without a person starting it needs approval, `UNATTENDED_UNTIL` and `UNATTENDED_CLUB`. See
[operations](docs/operations.md). The optional worker container migrates on startup and uses
the Compose database regardless of the host URL in `.env`. The named volume persists across
restarts. The example credentials are for local development only.

## CLI

All commands use `uv run club-metrics` followed by a command below.

| Command | Behavior |
|---|---|
| `search NAME [--platform P]` | Discover current-season IDs by name. Defaults to `common-gen5` independently of `.env`. |
| `backfill` | Poll all categories and force all snapshots. EA only exposes a recent window. |
| `collect [--unattended [--classify]]` | Poll once, including aggregates when due. Schedulers add the options. The first requires `UNATTENDED_UNTIL` and `UNATTENDED_CLUB`. The second classifies what was stored, in the same run. |
| `worker` | Repeat cycles, with backoff on refusals or rate limits. Requires `UNATTENDED_UNTIL`. |
| `app [--port N]` | Serve the [private application](docs/private-app.md) at `127.0.0.1`. Needs `uv sync --extra app` and a read-only database role. |
| `key NAME [--role owner]` | Create one person's key for the [hosted application](docs/deployment.md#who-can-open-it). Prints it once and stores nothing. |
| `backup FOLDER` / `restore MANIFEST` | Copy the database, and prove the copy by [restoring it](docs/operations.md#backup-and-restore) into the empty `RESTORE_DATABASE_URL`. |
| `backup-key FILE` / `backup-check FOLDER` | Create the key for [encrypted copies](docs/operations.md#encrypted-copies-outside-the-host), and check those copies where they are kept. |
| `status [--strict]` | Show sync times, latest run, match coverage, latest snapshot confirmations, suspected gaps, league matches missing from the archive, unresolved rejections and [what needs attention](docs/operations.md#knowing-when-something-is-wrong). |
| `baseline FILE` | After collection, save private JSON as a `manual:in_game` snapshot. Its timestamp is the import time. Needs the database owner's login. See [in-game observations](#in-game-observations). |
| `classify` | Classify stored matches offline after collection or baseline changes. The hosted schedule does this in the same run. Appends changes to conclusions, evidence or rule version. |
| `validate [--template FILE [--match ID] [--statistics NAME ...]]` | Compare stored rows and recorded screens privately. With `--template`, write a blank form for one match, optionally limited to selected fields. |
| `evidence [--policy FILE]` | Print private JSON on match context and per-player coverage under [the evidence policy](backend/app/judging/policy.toml) or your own copy. |

`collect` and `backfill` exit 1 for failed or partial cycles, and while a pause that EA
imposed lasts. An overlapping run skips and exits 0. Unauthorized unattended collection exits 3. A missing leaderboard entry is recorded as `not_found` and can coexist with
a successful run.

Run `classify` before reading `evidence`. The report withholds stale conclusions and
sets `classification_needed` if any need refreshing. A policy period limits appearances
and matches shown. Phase inference can still use later results and observations.
Neither inferred phases nor post-match ratings establish what was known at kickoff.
Keep both the input and policy fingerprints with private exports.

**Health measures match freshness.** `status` exits 1 if there has never been a successful
match sync or the last one is older than the poll interval plus 25 minutes, or three intervals if
that is shorter. With `--strict` it also exits 1 for anything listed under `attention`. A recent sync
can coexist with a later failure, missing snapshots, old gaps or field warnings. Inspect these
separately.

### In-game observations

EA's API never states whether a match was a promotion or relegation match. Only you can.
A `baseline` file may hold any JSON object. These keys are checked and used by `classify`:

```json
{
  "observed_at": "2026-12-27T20:15:00Z",
  "phase": "promotion",
  "matches": {"1234567890": "promotion"}
}
```

`phase` is what the game showed at `observed_at`, before the next league match. `matches`
maps EA match IDs (listed by `evidence`) to the phase you saw. Use `league`, `promotion`
or `relegation`, and only for what you saw in game. A later file overrides an earlier one,
`null` withdraws a statement, and all files are kept.

Use `screens` only for identified single-match performances. Keep cumulative season,
squad and archetype captures separate. Create a blank form with `validate --template`
and follow the [in-game procedure](docs/in-game-validation.md). Internal agreement
does not establish individual credit.

## Configuration

Environment variables override `.env`. See [the example](.env.example) for all defaults.

| Variable | Default or meaning |
|---|---|
| `DATABASE_URL` | Required PostgreSQL URL. Accepts `postgres://`, `postgresql://` or `postgresql+psycopg://`. |
| `EA_CLUB_ID` / `EA_CLUB_NAME` | Required numeric ID and optional name check. Collection stops at a mismatch, before anything but the name is requested. |
| `EA_PLATFORM` / `EA_GAME_EDITION` | `common-gen5` / `fc27`. Edition is a local label. |
| `POLL_INTERVAL_SECONDS` | 300, minimum 60. EA responses can be cached. |
| `AGGREGATE_INTERVAL_SECONDS` | 3600, minimum 300. Controls club verification, member totals and playoff history. |
| `CYCLE_BUDGET_SECONDS` | 240. No request starts later than this into a cycle. |
| `UNATTENDED_UNTIL` / `UNATTENDED_CLUB` | Unset. `worker` and `collect --unattended` refuse to run unless this time, with an offset, is in the future and the approved club, as `edition/platform/ID`, is the configured one. |
| `HEARTBEAT_URL` | Unset. Requested after each successful unattended sync. See [monitoring](docs/operations.md#an-outside-monitor). |
| `JOB_HEARTBEAT_URL` | Unset. Requested only when the run was complete and its matches were classified. |
| `BACKUP_RECIPIENT` / `BACKUP_HEARTBEAT_URL` | Unset. With the first, `backup` writes [encrypted copies](docs/operations.md#encrypted-copies-outside-the-host) only. `--receipts` requires it. The second is requested after each clean `backup-check`. |
| `RESTORE_DATABASE_URL` / `PG_BIN` | Empty target for `restore`, and the folder of PostgreSQL's client programs if not on the path. |
| `APP_DATABASE_URL` / `APP_HOLD_AFTER` / `APP_HIDDEN_PLAYERS` / `APP_INFORMED_AT` | The application's [settings](docs/private-app.md#run-it). |
| `APP_PEOPLE` / `APP_SESSION_SECRET` / `APP_PRIVATE_APPROVED` | Read only by the [hosted application](docs/deployment.md#settings). |
| `LOG_LEVEL` | `INFO` |

Stop the worker before an edition rollover. EA's URL omits the edition, so collection could
mix games under one label. Keep baselines in `private/` and live responses in `captures/`.
Treat logs, exports and backups as private, including opponent data in raw JSON.

## Verification

`uv run pytest` skips database tests unless `TEST_DATABASE_URL` is set. Use a dedicated
database whose name contains `test` and a user allowed to create schemas. Each run creates
and removes its own schema. For the local Compose database, create the test database once
with `docker compose exec db createdb -U clubmetrics clubmetrics_test`.

```sh
export TEST_DATABASE_URL=postgresql://clubmetrics:clubmetrics@localhost:5432/clubmetrics_test
uv sync --locked --all-extras
uv run --extra app pytest
uv run ruff check .
uv run ruff format --check .
```

The full suite imports the optional app and tests its login with a role allowed to create roles.
For the client, run `npm ci`, `npm test` and
`npm run build` in `frontend/`. After changing the API, run `npm run types` and commit the result.

Backup tests also need `pg_dump` and a user allowed to create databases. They remove only the
databases they create.

In PowerShell use `$env:TEST_DATABASE_URL = 'postgresql://clubmetrics:clubmetrics@localhost:5432/clubmetrics_test'`.
The optional live check reads `EA_LIVE_CLUB_ID` and `EA_PLATFORM` from the process environment.
Use a recently active public club and run `uv run pytest backend/tests/test_live.py`.
The [inventory query](scripts/data_inventory.sql) and [readiness report](scripts/evidence_readiness.py)
check stored data without contacting EA. Keep their output private.
