# ClubMetrics architecture

ClubMetrics preserves a club's match history beyond EA's recent window. The longer-term
goal is a private, explainable season competition that accounts for different positions.
Ordinary collection must run independently of any player's console, presence or account.

**Implemented scope** · One Python package, a synchronous polling worker, a CLI and
PostgreSQL. See [operations](README.md), [verification and open decisions](docs/phase-1.md)
and [the data contract observed in practice](docs/data-inventory.md).

## Data flow

```mermaid
flowchart LR
    EA["EA Clubs JSON"] --> Client["HTTPX client and parser"]
    Client --> Worker["Collector"]
    Worker --> DB[("PostgreSQL")]
    Manual["Optional in-game observation"] --> DB
    DB --> Status["Status and inventory"]
```

| Boundary | Responsibility |
|---|---|
| [CLI](backend/app/main.py) and [settings](backend/app/config.py) | Validate configuration, select a command and manage worker shutdown. |
| [EA adapter](backend/app/ea/) | Identify the client, fetch JSON, normalize strings and UTC timestamps, and preserve unknown fields. |
| [Ingestion](backend/app/ingestion/) | Schedule work, isolate endpoint failures, coordinate transactions and report coverage. |
| [Models](backend/app/db/models.py) and [migrations](backend/migrations/) | Define the relational schema, constraints, indexes and JSONB evidence. |
| [Tests](backend/tests/) | Synthetic HTTP responses, real PostgreSQL integration and a separate opt-in live contract check. |

Source of requests is `https://proclubs.ea.com/api/fc/`, used by the
[EA Clubs website](https://www.ea.com/games/ea-sports-fc/fc-27/clubs).
Treat the integration as unsupported. Do not automate game clients, use player credentials
or bypass access restrictions. Community [endpoint notes](https://1erkandogan.github.io/fc27-clubs-api/endpoints/)
and [SDK](https://github.com/alex-jordan547/proclubs-sdk) are discovery aids only.

## One collection cycle

1. Acquire a session advisory lock for edition, platform and club. Mark abandoned runs
   interrupted. The deployment needs session affinity and a second connection for writes.
2. Resolve `clubs/info` on first use and periodically thereafter. Fetch `clubs/overallStats`
   and the exact club ID from `currentSeasonLeaderboard/search` each cycle. Polling both
   independently preserves changes that arrive before or after the match listing.
3. Retry quarantined matches, then request `clubs/matches` separately for league, playoff
   and friendly. Request ten per category. There is no known historical paging mechanism.
   Record disjoint newer windows before importing, then write oldest first. Empty results
   after prior history are suspect. Overlap cannot prove continuity.
4. Fetch `members/stats`, `members/career/stats` and `club/playoffAchievements` on their
   slower schedule. Keep sources separate. Finish the run with endpoint outcomes and counts.
5. Retry transient failures with bounded jitter and honor `Retry-After`. A refusal or
   exhausted rate limit stops subsequent requests in that cycle. The worker backs off.
   Review persistent schema errors, blocks and stale snapshots before trusting coverage.

## Persistence rules

- Scope EA club, player and match IDs by edition and platform. Join through internal keys.
  A match can have multiple tracked `club_matches` views. A performance is unique per
  view and player. Display names can change. Membership activity is a gamertag-based hint.
- Compare hashes in a batch per category. Ignore volatile `timeAgo` and club `details`.
  Save new or changed matches, tracked views, memberships and player statistics atomically.
  A correction refreshes already tracked sides present in the payload. Opponents remain
  raw unless separately tracked.
- Retain prior distinct payloads in `match_revisions`. Preserve known values and previously
  seen participants if an update omits them. A normalized row can therefore span revisions.
  `rejected_matches` holds representable failures. Replay can fill missing records but
  cannot supersede an accepted view. A category conflict needs investigation.
- Preserve missing values as SQL nulls. Store snapshots on change per club and endpoint.
  The two observation times bound matching observations, without proving uninterrupted
  coverage. Store manual context separately. Do not conflate leaderboard and division points.
- Keep the database, backups and reports private. Restrict access and obtain agreement
  before sharing player data. Monitoring, backup and tested restore belong in deployment.

## Roadmap and decision boundaries

| Phase | Scope |
|---|---|
| 1 · Collection | Local implementation above. Hosted continuity and intended-club acceptance remain open. |
| 2 · Classification research | Validate progression against observations before assigning competition state. |
| 3 · Judging | Agree on season boundaries, participation, position handling, match inclusion and explainability. Keep policy versioned and reproducible. |
| 4 · Read API | Add typed, paginated FastAPI endpoints for matches, players, coverage and later standings. |
| 5 · Dashboard | Add a private web client for profiles, comparisons, match history and the competition. |
| 6 · Operations | Extend deployment monitoring, access controls, recovery checks and feedback as usage grows. |

For Phase 2, capture a private baseline with observed time, season, division, in-game
points, remaining chances and phase. Compare sequential evidence across regular league,
promotion, relegation, playoffs, transitions, failed attempts and resets. The original
comparison of four reported promotion games with six earlier games found no discriminator.
Keep a deciding match distinct from a competition phase. Leave ambiguous cases unknown,
especially when several games span two observations.

Any future classification should belong to a club's view of a match and retain source,
confidence, evidence, rule version and change history. Manual corrections need an approved
workflow that leaves the source records intact. No classification table, scoring logic,
API, frontend or additional service is needed for the collector.
