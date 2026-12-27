# ClubMetrics — Architecture

**Status:** Proposed architecture; Phase 1 implementation pending  
**Purpose:** Automated EA SPORTS FC 27 Clubs analytics and position-aware player awards.

## 1. Product vision

ClubMetrics provides a group of Pro Clubs players with a shared, continuously updated record of their performances and a transparent, season-long Ballon d'Or-style competition. The initial audience is one active cross-platform club. The design should support additional clubs later without requiring a distributed system.

The application must capture matches even when its owner is offline or not participating. It must never depend on a player's console, game client, screenshots, or manual input for ordinary statistical ingestion.

### MVP scope

- Automatically import club matches, player performances and club progression.
- Retain historical data beyond EA's limited recent-match window.
- Provide player profiles, match history, comparisons and award standings.
- Calculate explainable, position-adjusted rankings and incorporate match importance where reliably known.

### Non-goals

- Live in-match telemetry or a game overlay.
- Game memory access, client modification, account credentials or game automation.
- A multi-tenant SaaS, real-time streaming infrastructure or microservices.
- Reconstructing unavailable historical matches or inventing missing stats.

## 2. Architecture and technology

Use a modular Python backend with two runtime entry points: a scheduled ingestion worker and a read-oriented REST API. Both share one codebase and a PostgreSQL database. The frontend is a separate web client.

```mermaid
flowchart TD
    EA["EA Clubs JSON endpoints"] --> W["Python ingestion worker"]
    W --> DB[("PostgreSQL")]
    DB --> C["Match classification"]
    C --> DB
    DB --> S["Performance scoring"]
    S --> API["FastAPI REST API"]
    DB --> API
    API --> UI["Next.js dashboard"]
```

| Layer | Technology | Rationale |
|---|---|---|
| Language | Python 3.12+ | Familiar ecosystem; suitable for API integration and analytics |
| HTTP client | HTTPX | Timeouts, structured responses and testable transport |
| API | FastAPI, Pydantic | Typed contracts and input validation |
| Persistence | PostgreSQL, SQLAlchemy 2, Alembic | Relational integrity, migrations, JSONB for raw payloads |
| Scoring | Python; NumPy/pandas only when useful | Reproducible performance analysis |
| Frontend | Next.js / React (later) | Responsive shared dashboard |
| Testing | pytest, mocked HTTP transport, PostgreSQL integration tests | Deterministic and production-relevant checks |
| Tooling | Ruff, Docker, GitHub Actions | Consistent development and CI |

Avoid adding Redis, Celery, Kafka, Kubernetes or a separate analytics service until a demonstrated workload requires them. Choose a hosting provider after testing its ability to reach EA and confirming budget and service availability.

## 3. External data contract

Base URL: `https://proclubs.ea.com/api/fc/`.

The known endpoints were successfully tested against the initial club. They are used by EA's website, not a supported public developer API. No API key or EA login was required in the tests.

| Endpoint | Parameters (besides platform) | Purpose |
|---|---|---|
| `allTimeLeaderboard/search` | `clubName` | Discover club IDs |
| `currentSeasonLeaderboard/search` | `clubName` | Current-season aggregates and division code |
| `clubs/info` | `clubIds` | Club metadata |
| `clubs/overallStats` | `clubIds` | Career aggregates and progression counters |
| `clubs/matches` | `clubIds`, `matchType`, `maxResultCount` | Recent matches and player records |
| `members/stats` | `clubId` | Member aggregates |
| `members/career/stats` | `clubId` | Member career aggregates |
| `club/playoffAchievements` | `clubId` | Season playoff history |

Use `platform=common-gen5` for the initial PC/PS5 club. Configure the game edition, platform and EA club ID rather than hardcoding them in source.

### Validated constraints

- Recent match history is limited to ten matches per supported category; no known pagination.
- Known match types are `leagueMatch`, `playoffMatch`, and `friendlyMatch`. A direct `promotionMatch` request was rejected.
- League, promotion and relegation matches appear to share the same league match type. A comparison of four reported promotion matches and six earlier games produced no reliable distinguishing field.
- Current-season match totals and scores matched the in-game season screen; division codes require mapping validation. The API's leaderboard points are not the in-game division points.
- Some aggregate endpoints have different scopes, and player career totals may exceed team season totals. Never merge these into a single metric without establishing scope.
- EA may change fields, return empty results, delay updates or reject requests; treat the integration as best-effort.
- Encoded event aggregates should be preserved, not interpreted until event meanings are validated.

References: [EA Clubs website](https://www.ea.com/games/ea-sports-fc/fc-27/clubs), [community endpoint reference](https://1erkandogan.github.io/fc27-clubs-api/endpoints/), [community SDK](https://github.com/alex-jordan547/proclubs-sdk). Review EA's applicable terms and rate limits before deployment; do not evade access restrictions.

## 4. Data model

Use internal primary keys for relationships and edition-scoped external IDs for ingestion identity. Store timestamps in UTC. Preserve source records in JSONB alongside normalized fields; use nullable fields for unknown data rather than converting missing values to zero.

| Entity | Essential data and constraints |
|---|---|
| `clubs` | edition, platform, EA club ID, display name; unique (edition, platform, EA club ID) |
| `players` | edition, platform group, EA player ID, current gamertag; use stable external ID, not display name, as identity |
| `club_memberships` | club, player, last seen, active status; unique (club, player) |
| `matches` | edition, platform, EA match ID, played_at, API match type, raw JSON; unique (edition, platform, EA match ID) |
| `club_matches` | match, club, opponent EA ID/name, result, goals for/against, DNF flags; unique (match, club) |
| `player_match_stats` | club-match, player, position, rating, goals, assists, shots, passes attempted/completed, tackles attempted/completed, saves, clean sheets, cards, participation duration, MOTM, raw JSON; unique (club-match, player) |
| `club_snapshots` | club, observed_at, source endpoint, season context when known, division code, points, promotion/relegation counts, streak, raw JSON |
| `player_stat_snapshots` | club, observed_at, source endpoint, raw aggregate response; keep career/current scope distinct |
| `match_classifications` | club-match, category, source, confidence, evidence, rule/version, updated_at; retain history when classification changes |
| `ingestion_runs` | started_at, finished_at, club, endpoint results, status, counts, error summary |

Index match timestamps, club/player foreign keys, and snapshot observation timestamps. Store match and performance rows in one logical transaction so retries never leave duplicate or partial match records. Keep opponent players out of the initial normalized dataset unless needed; minimize unnecessary data collection.

## 5. Phase 1 — ingestion and persistence

**Priority:** Deploy collection before implementing the frontend or award formula.

### Worker behavior

1. Resolve the configured club ID and verify the platform.
2. Fetch recent league, playoff and friendly matches on a configurable interval; start with five minutes, adjust based on observed limits and volume.
3. Validate response shape and normalize numeric strings, identifiers and timestamps.
4. Upsert matches and participating tracked-club players by external IDs. Preserve raw payloads and tolerate unknown additional fields.
5. Capture progression snapshots around newly detected matches; periodically collect player aggregates at a lower frequency.
6. Log successful/failed requests independently, last successful sync, inserted rows, match IDs and any suspected gaps.
7. Retry transient timeouts, 429 and 5xx responses using bounded exponential backoff and jitter; honor Retry-After. Treat persistent 403/auth failures or schema errors as operational issues and stop or slow affected requests rather than bypassing them.
8. Use a single active worker (or database lock) so scheduled runs do not overlap. Persist across restarts and never require an owner to be online.

A scheduled polling interval is not a completeness guarantee: more than ten uncollected matches, upstream outages, or inconsistent responses can lose history. Detect known gaps where possible and expose freshness rather than fabricating data.

### Initial backfill

Import the available recent matches by category, the member totals and current progression baseline. Keep historical completeness explicitly bounded by the first reliable sync. Use a private configuration and baseline observation supplied by the club owner; do not commit player identifiers, raw live responses or club-specific configuration to the public repository.

### Acceptance criteria

- [ ] Repository scaffold, dependencies, environment example and local Docker database documented.
- [ ] EA client retrieves the configured club, matches, members and progression snapshots.
- [ ] Alembic migration creates the database schema from scratch.
- [ ] A repeat ingestion of identical data creates no duplicate matches or player performances.
- [ ] Newly detected matches persist with their participants and raw source data.
- [ ] Failed and malformed responses are handled without silently dropping existing history.
- [ ] Progression snapshots are timestamped and queryable independently of match data.
- [ ] Unit tests cover parsing, identity, duplicate detection and retry policy; integration tests cover migrations and persistence.
- [ ] Collector is deployed with persistent storage and restart/retry behavior verified.
- [ ] A real match played while the owner is offline is successfully ingested.
- [ ] Last successful sync and suspected collection gaps are observable.

## 6. Phase 2 — competition classification research

Use a server-side state machine based on validated game rules and sequential progression snapshots. Store the starting state privately: observed season, division, league points, chances remaining and current phase.

Potential states: regular league, promotion phase, relegation phase, seasonal playoff and unknown. A promotion-clinching or relegation-deciding match is a separate importance flag, not a substitute for match category.

Compare snapshots before and after matches. Validate the encoded division mapping, points accumulation, promotion/relegation thresholds, lost chances, failed attempts, and season resets against occasional in-game ground-truth observations. Do not assume leaderboard points equal division points. Validate transitions over multiple campaigns including failures as well as successes.

Classifications must carry source (`api`, `inferred`, `manual`, or `unknown`), evidence and confidence. When polling misses intermediate states, leave ambiguous matches unknown. A future authorized manual override may correct ambiguous classifications without modifying raw stats. The ordinary collector must function without any screenshots or player participation.

Suggested initial importance multipliers, subject to validation and group agreement: league 1.0, promotion/relegation 1.25, decisive match or seasonal playoff 1.5. Friendlies may be excluded or downweighted. Do not award high-stakes bonuses to unverified matches.

## 7. Later phases

| Phase | Deliverable |
|---|---|
| 3 — Analytics | Position-aware per-match scoring, consistency, contribution, participation thresholds, configurable importance weights and transparent season rankings |
| 4 — API | Read endpoints for clubs, players, matches, standings and data coverage; versioned pagination and validated filters |
| 5 — Dashboard | Responsive club overview, match history, player profiles/comparison and live award race |
| 6 — Production | Health checks, backup/restore, observability, CI/CD, user feedback, privacy and access controls |

The Ballon d'Or score must be reproducible from a versioned formula and stored source data. Avoid double-counting goals/assists and EA rating, treating missing time as zero, or favoring only forwards. Evaluate role-adjustment, minimum appearances, volume versus per-match quality and DNF participation rules with the group before finalizing a formula.

## 8. Proposed repository layout

```text
club-metrics/
├── ARCHITECTURE.md
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── compose.yaml
├── backend/
│   ├── app/
│   │   ├── config.py
│   │   ├── main.py
│   │   ├── ea/
│   │   ├── ingestion/
│   │   ├── db/
│   │   ├── classification/
│   │   ├── analytics/
│   │   └── api/
│   ├── migrations/
│   └── tests/
├── frontend/                 # Later phase
└── .github/workflows/
```

Build only the modules needed for the current phase; add remaining directories when implemented. Proposed configuration includes `DATABASE_URL`, `EA_CLUB_ID`, `EA_CLUB_NAME`, `EA_PLATFORM`, `EA_GAME_EDITION` and `POLL_INTERVAL_SECONDS`. Commit only example values. Keep credentials, private identifiers, logs and captured fixtures with real player data out of version control. Use anonymized fixtures in CI.

## 9. Operational and product principles

- **Autonomy:** all scheduled data collection executes on a persistent server, independent of player devices.
- **Data integrity:** raw records, stable IDs, transactional upserts, traceable provenance, and honest handling of missing history.
- **Explainability:** visible scoring factors, classification confidence and formula versions.
- **Privacy:** keep the initial dashboard private or invite-only where appropriate; obtain agreement before publicly exposing friends' player data. Use least-privilege database credentials and secure configuration.
- **Simplicity:** one database, one Python codebase, one scheduler/worker, and a web client. No premature scaling.
- **Real outcomes:** track actual adoption and operational metrics after deployment; distinguish prospective users from active users.

## 10. Open decisions

1. Hosting provider and budget for a continuously running worker and durable PostgreSQL.
2. Exact game progression rules and whether automatic phase classification is reliable enough.
3. Award season boundaries (EA season versus full annual cycle), role-specific formula and eligibility thresholds.
4. Match category inclusion and weighting, including DNF.
5. Dashboard visibility, friend access and authorized correction workflow.

Phase 1 can proceed without resolving decisions 2–5. Its immediate objective is to preserve data and establish a trustworthy foundation for the rest of ClubMetrics.
