# ClubMetrics architecture

ClubMetrics preserves a club's match history beyond EA's recent window. The longer-term
goal is private, explainable annual and monthly awards that account for different positions.
Ordinary collection must run independently of any player's console, presence or account.

**Implemented scope** · One Python package, a synchronous polling worker, a CLI, PostgreSQL
and a private application for one computer. See [commands](README.md), [operations](docs/operations.md), [verification and open decisions](docs/phase-1.md),
[the statistical inventory](docs/data-inventory.md),
[classification findings](docs/phase-2.md) and [statistics findings](docs/phase-2b.md).

## Data flow

```mermaid
flowchart LR
    EA["EA Clubs JSON"] --> Client["HTTPX client and parser"]
    Client --> Worker["Collector"]
    Worker --> DB[("PostgreSQL")]
    Manual["Optional in-game observation"] --> DB
    DB --> Status["Status and inventory"]
    DB --> Classify["Classification"] --> DB
    DB --> Evidence["Evidence report"]
    DB --> Validate["Statistics validation"]
    DB -- "read-only" --> App["Private application"]
```

| Boundary | Responsibility |
|---|---|
| [CLI](backend/app/main.py) and [settings](backend/app/config.py) | Validate configuration, select a command and manage worker shutdown. |
| [EA adapter](backend/app/ea/) | Identify the client, fetch JSON, normalize strings and UTC timestamps, and preserve unknown fields. |
| [Ingestion](backend/app/ingestion/) | Run bounded, repeatable cycles, isolate endpoint failures, coordinate transactions and report coverage and probable losses. |
| [Judging](backend/app/judging/) | Classify stored matches, assess participation, define and test statistics, and report coverage under a versioned policy. Runs on demand, never calls EA and never changes source records. |
| [Application](backend/app/api/) and [client](frontend/) | Describe the stored evidence with its uncertainty, read-only and on this computer. See [limits](docs/private-app.md). |
| [Models](backend/app/db/models.py), [migrations](backend/migrations/) and [backup](backend/app/db/backup.py) | Define the relational schema, constraints, indexes and JSONB evidence. Copy it and prove the copy. |
| [Tests](backend/tests/) | Synthetic HTTP responses, real PostgreSQL integration and a separate opt-in live contract check. |

Source of requests is `https://proclubs.ea.com/api/fc/`, used by the
[EA Clubs website](https://www.ea.com/games/ea-sports-fc/fc-27/clubs).
Treat the integration as unsupported. Do not automate game clients, use player credentials
or bypass access restrictions. Community [endpoint notes](https://1erkandogan.github.io/fc27-clubs-api/endpoints/)
and [SDK](https://github.com/alex-jordan547/proclubs-sdk) are discovery aids only.

## One collection cycle

1. Acquire a session advisory lock for edition, platform and club. Mark abandoned runs
   interrupted. Every collection transaction uses the lock-owning connection. PostgreSQL
   ends a frozen idle session after the budget plus two minutes. A cycle keeps no
   state in memory: a pause after a refusal is stored and binds later processes.
2. Resolve `clubs/info` on first use and periodically thereafter. Fetch `clubs/overallStats`
   and the exact club ID from `currentSeasonLeaderboard/search` each cycle. Polling both
   independently preserves changes that arrive before or after the match listing.
3. Retry quarantined matches, then request `clubs/matches` separately for league, playoff
   and friendly. Request ten per category. There is no known historical paging mechanism.
   Record disjoint newer windows before importing, then write oldest first. Empty results
   after prior history are suspect. Overlap cannot prove continuity. Status compares EA's
   season counter with the stored league matches to find losses the window cannot show.
4. Fetch `members/stats`, `members/career/stats` and `club/playoffAchievements` on their
   slower schedule. Keep sources separate. Finish the run with endpoint outcomes and counts.
   **Every request concerns the configured club.** The client refuses any other club ID before
   sending. Opponents are known only from our own matches. The season search takes our club's
   name and only our own entry is kept.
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
  before sharing player data.

## Roadmap and decision boundaries

| Phase | Scope |
|---|---|
| 1 · Collection | Local backfill and repeat verified on the intended club. |
| A · Operation | Scheduled cycles and loss detection run on Vercel as [a trial](docs/deployment.md#the-trial), now paused. Outside monitoring and encrypted copies are [prepared and optional](docs/operations.md). EA access is unresolved. |
| 2 · Judging foundation | Classification, participation and evidence coverage under the [constitution](docs/judging-constitution.md). [Findings](docs/phase-2.md). |
| 2B · Validation | Statistics catalogue, validation against stored rows and in-game screens. [Findings and readiness](docs/phase-2b.md). Confirming the catalogue and progression rules needs [owner captures](docs/in-game-validation.md). |
| 3A · Methodology | [Approved policy and open decisions](docs/judging-methodology.md), backed by [synthetic comparisons](docs/phase-3a.md). No scoring. |
| 3B · Evidence | **Current.** [Validation plan](docs/phase-3b.md) for attribution, roles, norms and lost evidence. [Stored matches first](docs/phase-3b.md#archive-first), manual captures only for what they cannot answer. |
| 3C · Synthetic method | Closed. [Reviewed candidate on invented appearances](docs/phase-3c.md), without a real-data adapter. Every number and evidence gate remains open. |
| 3D–3E · Judging | Blind trial and release, in the order of the [prerequisites](docs/judging-methodology.md#prerequisites-for-scoring). |
| 4 · Read API | [First version](docs/private-app.md) for coverage, matches and players, on synthetic data. Awards later. |
| 5 · Dashboard | First private client for the same views. Comparisons and awards need separate approval. |
| 6 · Operations | Extend deployment monitoring, access controls, recovery checks and feedback as usage grows. |

Classifications belong to a club's view of a match. Each append-only
`match_classifications` row holds the value, certainty, source, evidence and rule version.
The report rechecks the latest row per match and aspect against one database snapshot.
It withholds stale conclusions and flags participants omitted from corrected rosters.
The phase before a match is separate from its effect on progression. Owner observations
add snapshots. Cases with several possible explanations stay ambiguous.

Statistics are derived from raw rows on demand and never stored. The
[catalogue](backend/app/judging/statistics.py) alone gives event codes a meaning, and reports carry
its fingerprint. Measurements require exact internal agreement. Individual attribution
remains unverified. Keep observations in private manual snapshots. New integer fields
can start under `other` and enter the catalogue through a reviewed mapping with a new
declaration date. Reuse raw events and screen history without changing ingestion.

This on-demand process reads a club's full history, including for a date-limited report.
Measure runtime and memory on longer archives before using it for interactive requests.

Capture private in-game observations across regular league, promotion, relegation,
transitions, failed attempts and resets to confirm the inferred rules. Approved policy does not
open scoring, which stays behind its prerequisites. The private application describes evidence
only. Real data, hosting and sharing each need the owner's approval.
