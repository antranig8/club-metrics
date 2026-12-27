# Available data for judging research

**Verified 2026-12-27** · Four public `common-gen5` clubs selected for category
coverage. The [intended-club check](phase-2.md#independent-review) was separate.
These are recent windows from
2026-11-26 through 2026-12-27 UTC. The sample cannot establish season coverage or
typical performance by role.

| Requested category | Clubs | Matches | Tracked player rows | Zero seconds | Team goals differ from player sum |
|---|---:|---:|---:|---:|---:|
| `leagueMatch` | 4 | 37 | 126 | 6 | 5 |
| `playoffMatch` | 1 | 6 | 12 | 0 | 1 |
| `friendlyMatch` | 1 | 10 | 110 | 9 | 2 |
| **Total** | **4 distinct** | **53** | **248** | **15** | **8** |

Each match had one tracked side in this sample. All 248 player rows matched EA's
per-club player keys, across 27 distinct player IDs. A separate comparison of the
stored JSON with PostgreSQL checked both scores, opponent identity, category, UTC
timestamp, result, DNF flags, participant sets, player blobs and **3,968 player values**
(16 fields per row). All matched, with no nulls in those 16 fields. One opponent lacked
a name. This verifies the mapping, not EA's measurement accuracy.

## Match and club evidence

| Stored location | Verified source and interpretation |
|---|---|
| `matches` | `matchId`, Unix `timestamp` → `played_at`, requested `api_match_type`, edition/platform, first seen, hash and full JSONB. Category codes in `clubs[clubId].matchType` were 1, 3 and 5 respectively. |
| `club_matches` | Opponent key and `details.name`, `goals` / `goalsAgainst`, result and source, each side's `winnerByDnf`. Eight DNF matches, five wins and three losses. No per-player DNF attribution. |
| Outcome | `wins`, `losses`, `ties` supplied 43 results. Raw `result` was 1, 2 or 4 for ordinary wins, losses or draws and 16385 or 10 for DNF wins or losses. All ten friendlies had zero flags and code 0, so the collector used the score. |
| Raw context | `TEAM`, `date`, `score`, `details` including team, region and kit metadata, `timeAgo`, both rosters and `aggregate`. No established semantics for all aggregate fields. `season_id` and `gameNumber` were zero throughout. |

## Player evidence

Identity comes from the `players[clubId][playerId]` key. `playername` supplies the
latest known gamertag on `players`. The original per-match name remains in
`player_match_stats.raw`. The following mappings describe the other normalized fields.

| EA keys | `player_match_stats` columns | Interpretation limits |
|---|---|---|
| `pos`, `rating`, `secondsPlayed` | `position`, `rating`, `seconds_played` | Broad role, EA rating and reported duration. No validated role timeline. |
| `goals`, `assists`, `shots` | Same names | Counts only. Team goals cannot reliably be allocated to these players. |
| `passattempts`, `passesmade` | `passes_attempted`, `passes_completed` | 36 rows had no attempts. |
| `tackleattempts`, `tacklesmade` | `tackles_attempted`, `tackles_completed` | 62 rows had no attempts. Neither passing nor tackling had completions above attempts. |
| `saves`, `goalsconceded` | `saves`, `goals_conceded` | Player goals conceded differed from the team in 31 rows, including 21 with positive time. One forward recorded a save. |
| `cleansheetsdef`, `cleansheetsgk` | `clean_sheet_defender`, `clean_sheet_goalkeeper` | 25 defender and 7 keeper flags. One of each occurred with zero seconds. |
| `redcards`, `mom` | `red_cards`, `man_of_the_match` | Five reds. 31 tracked MOTM flags. No tracked winner in 22 matches. |

**Participation requires a decision.** All 15 zero-second rows had rating 3.00.
Positive durations ranged from 105 to 5,650 seconds, with 164 above 5,400.
`gameTime` differed from `secondsPlayed` in 11 rows. Preserve the reported clocks
separately. Zero attempts, zero seconds and unknown values have different meanings.

**Role coverage is uneven.** There were 68 forward, 113 midfielder, 52 defender and
15 goalkeeper rows. Ten IDs appeared in multiple roles. All goalkeeper rows came
from one player. All defender and goalkeeper rows came from one club. Playoff rows
covered only midfielders and forwards. This sample cannot calibrate positional fairness.

### Raw-only player keys

All 39 player keys were present on each row. Beyond the 16 mappings and `playername`,
the remaining 22 are preserved for research.

- `gameTime`, `realtimegame`, `realtimeidle`, `archetypeid`, `namespace`, `vproattr`,
  `vprohackreason`, `userResult`, `SCORE`, `wins`, `losses`. Eleven IDs appeared with
  multiple `namespace` values. Do not use it as an identity key.
- `ballDiveSaves`, `crossSaves`, `goodDirectionSaves`, `parrySaves`, `punchSaves`,
  `reflexSaves` and `cleansheetsany`. The last was always zero. Save subtype overlap
  and attribution are unverified.
- `match_event_aggregate_0` through `_3`. The first two were nonempty on 132 and 81
  rows respectively. The other two were empty. EA publishes no dictionary. Codes for goals,
  assists, shots and completed passes were later [corroborated](phase-2.md#event-codes).

**Named statistics can disagree with events.** The original [participation study](phase-2.md#participation)
reported 190 of 4,010 played rows with eight zero counts despite event activity.
The exit indicator and the cause of missing activity remain unverified.

No explicit yellow cards, expected goals, chance quality, interceptions, possession
losses, substitution timeline or promotion/relegation label were verified. Do not infer
these from opaque event strings or treat absence as zero.

## Independent snapshots

The four clubs produced 20 initial snapshots. Progression counters and membership
first/last match dates agreed with the source records.

| Endpoint | Evidence |
|---|---|
| `clubs/overallStats` | Games, wins/losses/ties, promotions, relegations, win and unbeaten streaks, skill rating. Raw goals, recent results/opponents, playoff and division history. |
| `currentSeasonLeaderboard/search` | Games, wins/losses/ties, promotions, relegations, division code and leaderboard points. Raw goals, clean sheets and playoff counts. No confirmed mapping to in-game division points or current phase. |
| `club/playoffAchievements` | Four historical entries across three nonempty responses. Raw `seasonId`, `seasonName`, `bestDivision` and `bestFinishGroup` cannot date an individual match. |
| `members/stats` and `members/career/stats` | 48 entries each, with names, games, goals, assists, rating average, MOTM, position, previous goals and position counts. The first also included profile details, passes/tackles made, success rates, red cards and clean sheets. No stable player ID observed. Keep the scopes separate. |
| `clubs/overallStats` for opponents | Stored in `opponent_snapshots` for matches up to 24 hours old. Skill rating and totals may already include the match. |
| `manual:in_game` | Optional owner-supplied JSON. Tested synthetically. No intended-club baseline was available. |

## Refresh on the intended club

Run [the read-only inventory](../scripts/data_inventory.sql) with `psql -X -v ON_ERROR_STOP=1 -d clubmetrics -f scripts/data_inventory.sql`
using the correct connection settings. It groups by local club key, checks coverage and
anomalies, and reports normalized nulls and raw key presence. Keep the output private.
Inspect `status`, revisions, rejections and snapshot timing before using any period.
The query measures current stored rows. Rechecking raw-to-normalized equality after
corrections also requires [revision history](../ARCHITECTURE.md#persistence-rules).
