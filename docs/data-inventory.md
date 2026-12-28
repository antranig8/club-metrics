# Statistical inventory

**Updated 2026-12-27 for Phase 2B.** The authoritative list of what EA's data can say about a
player, how far each statistic has been tested, and what is missing. The status column mirrors
[the catalogue in code](../backend/app/judging/statistics.py), and a test keeps them equal.
Findings and method are in the [Phase 2B notes](phase-2b.md). To confirm more statistics, follow
the [in-game procedure](in-game-validation.md).

| Status | Meaning | Use in judging |
|---|---|---|
| verified | EA field with a tested internal cross-check | Exact pairs available for research. Attribution unverified. |
| named_only | EA field without a supported cross-check | No |
| inferred | A test that could have failed supports the meaning, but no screen of ours does | No |
| experimental | A plausible community label that nothing here could have refuted | No |
| contradictory | The evidence conflicts | No |
| unavailable | EA supplies nothing that measures it | No |

Verified describes the meaning of a number inside EA's data. No statistic has yet been compared
with the club's own in-game screens.

**Stored evidence.** Ten league matches from 2026-12-24 and 25, both squads, 116 rows with
playing time from 58 IDs across 51 midfielder, 48 forward, 16 defender and 1 goalkeeper
appearances. Fractions count rows where either side is nonzero. These are exploratory data.
The 92 selected rows already passed the source checks within tolerance. Their agreement
cannot independently validate the same checks. "Third-party screens" means one
published comparison of one match and eight people by the
[community project](https://github.com/Interactive-63/eafc-pro-clubs-api-research/issues/1).

## Counting statistics

Statistics in one family count some of the same actions. Never credit two of them separately.

| Statistic | EA source | Status | Family | Evidence and limits |
|---|---|---|---|---|
| `goals` | `goals`, code 214 | **verified** | shooting | 39/44 overall, 35/35 selected |
| `shots` | `shots`, 217 + 218 | **verified** | shooting | 62/75 overall, 56/56 selected |
| `shots_on_target` | 217 | inferred | shooting | Equals 13 + 18 in 66/66. Never below goals, 42/42. Third-party screens agreed. The [pilot](phase-3b.md#pilot-result) agreed on one of two rows. |
| `shots_on_target_in_box` | 13 | experimental | shooting | Part of an exact split, but which part is inside is a community label. |
| `aerials_won_attacking` | 265 | experimental | aerials | Forwards 0.7 per full match, defenders 0.3 |
| `penalties_won` | 203 | inferred | fouls_won | Matches penalties conceded in 3 of 4 nonzero sides. Older tables call it a goal type. |
| `assists` | `assists`, 11 | **verified** | chance_creation | 33/39 overall, 26/26 selected |
| `second_assists` | 115 | inferred | chance_creation | Within team assists on 20/20 sides. Third-party screens agreed. |
| `shot_creating_passes` | 114 | experimental | chance_creation | Not key passes. A third-party screen showed three where this read zero. |
| `through_balls` | 152 | inferred | passing | Covers every through-ball assist, 22/22 |
| `crosses_completed` | 36 | inferred | passing | With failed crosses (37) equals attempts (157) in 33/33 |
| `switches_of_play` | 144 | experimental | passing | Label only |
| `passes_completed` | `passesmade`, 215 + 153 | **verified** | passing | 88/116 exact overall, 88/92 selected. Code 153 is provisionally associated with offside. |
| `passes_attempted` | `passattempts`, 215 + 216 + 153 | **verified** | passing | 84/116 exact overall, 84/92 selected |
| `passes_forward` | 30 | experimental | passing | Direction codes add up, but which is forward is a label. |
| `dribbles_completed` | 174 | inferred | dribbling | Third-party screens and both pilot rows agreed. About 12 per match, so closer to carries than to beating an opponent. |
| `players_beaten` | 112 | experimental | dribbling | At most the dribbles completed in 90/91 |
| `possession_lost` | 105 + 106 + 107 | contradictory | losses | Third-party screens agreed for only 4 of 8 people, the pilot for 0 of 2 |
| `fouls_won` | 4 | inferred | fouls_won | See fouls committed |
| `tackles_attempted` | `tackleattempts` | named_only | regains | No tested event total reproduces it. |
| `tackles_completed` | `tacklesmade` | named_only | regains | Code 164 differs in 6 of 60 nonzero comparisons even in the selected rows. |
| `tackles_won` | 164 | contradictory | regains | EA's field is 1 or 2 higher in 6 of 60 rows. Community sources also propose code 0. |
| `standing_tackles_won` | 229 | inferred | regains | With sliding tackles, equals code 164 in 68/73. Third-party screens agreed. |
| `sliding_tackles_won` | 230 | inferred | regains | As above, but nonzero in only 7 rows |
| `opponents_dispossessed` | 158 | experimental | regains | Within tackles won in 34/34 |
| `interceptions` | 6 | inferred | regains | Defenders 2.6, midfielders 1.8, forwards 0.7 per full match. Third-party screens agreed. |
| `possession_won` | 108 + 109 + 110 | contradictory | regains | Third-party screens agreed for only 4 of 8 people, the pilot for 0 of 2 |
| `blocks` | 5 | experimental | blocks | 8 nonzero rows, none from forwards. Third-party screens had two blocks. |
| `crosses_blocked` | 156 | experimental | blocks | 2 nonzero rows |
| `aerials_won_defending` | 266 | experimental | aerials | Defenders 1.0 per full match, others under 0.2 |
| `out_of_position` | 219 | experimental | none | Equals its five severity codes in 76/76. How the game decides it is unknown. |
| `saves` | `saves` | contradictory | saves | Eight saves cannot be reconciled with the proposed on-target codes. Those codes and the scope of saves are uncertain. |
| `good_direction_saves` | `goodDirectionSaves`, 267 | experimental | saves | Equal in the only keeper row |
| `fouls_committed` | 2 + 3 | inferred | fouls_committed | Equals opposing fouls won on 6 of 10 nonzero sides. Cause of gaps unknown. |
| `penalties_conceded` | 94 | inferred | fouls_committed | 3 of 4 nonzero sides, as for penalties won |
| `yellow_cards` | 95 + 213 | experimental | fouls_committed | One dismissal came with two of them |

## Other player fields

| Field | Status | Limits |
|---|---|---|
| Playing time | Verified as EA's clock | Zero seconds carries a rating of 3.00 and describes no performance. It can be a [lost record](phase-3b.md#pilot-result) of someone who played. |
| Rating | EA's number, **not comparable between players yet** | [Lower on surplus rows](phase-2b.md#attribution), with confounding by role, player and performance. On the pilot's surplus row EA gave 6.3 and the game 7.3. |
| Position | EA's broad role | No timeline of switches and no preferred position |
| Goals conceded, clean sheets | Team outcomes | They depend on ten other players, some of them AI. Not individual merit. |
| Man of the match | EA's selection | Criteria unknown |
| Red card | EA's field | Attribution on disputed rows is untested. |
| Archetype | Raw `archetypeid` | Player build, not a performance |

**Member totals cannot resolve attribution.** Their scope differs from the recent match window.
In the pilot, `members/stats` retained the surplus. Both member endpoints added a game for
the striker but no goal. Preserve those differences without reconstructing individual actions.

## Unavailable

Expected goals and assists, key passes, duels, passes under pressure, players bypassed, dribble
attempts, distance covered and possession share are shown in the game, but no field or code matched
them in the third-party comparison. The pilot also found no field for distance, sprint distance,
offsides or the heat map. Also missing are shot and position maps, substitution times,
AI players' own rows, errors leading to goals, shots faced by a keeper, and who left a match or
why. Goal-type codes such as headers or weak foot describe goals already counted, so they are
left out.

## When a row disputes its numbers

| Row state | Rows | Meaning | Research measurement |
|---|---:|---|---|
| reconciled | 92 | Within diagnostic tolerance, including pass differences up to two | Exact fields only |
| inflated | 17 | Positive discrepancies beyond tolerance including completed passes. Cause unknown. The surplus is [research only](judging-methodology.md#approved-decisions). | Exact fields only |
| withheld | 7 | Eight named counts are zero despite event activity | None |
| conflicting | 0 | Another disagreement | Exact fields only |
| unchecked | 0 | Missing input or insufficient activity | Informative exact comparisons only |

The `evidence` command lists internal agreements under `measurements`. Paired zeros require
another positive exact comparison. Inconsistent totals, unavailable comparisons and
named-only tackles stay under `disputed`. Neither source establishes individual credit.

## Phase 1 field check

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

## Player fields as stored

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

**Participation.** All 15 zero-second rows had rating 3.00.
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
  rows respectively. The other two were empty. EA publishes no dictionary. See
  [counting statistics](#counting-statistics) for the codes tested since.

## Independent snapshots

The four clubs produced 20 initial snapshots. Progression counters and membership
first/last match dates agreed with the source records.

| Endpoint | Evidence |
|---|---|
| `clubs/overallStats` | Games, wins/losses/ties, promotions, relegations, win and unbeaten streaks, skill rating. Raw goals, recent results/opponents, playoff and division history. |
| `currentSeasonLeaderboard/search` | Games, wins/losses/ties, promotions, relegations, division code and leaderboard points. Raw goals, clean sheets and playoff counts. No confirmed mapping to in-game division points or current phase. |
| `club/playoffAchievements` | Four historical entries across three nonempty responses. Raw `seasonId`, `seasonName`, `bestDivision` and `bestFinishGroup` cannot date an individual match. |
| `members/stats` and `members/career/stats` | 48 entries each, with names, games, goals, assists, rating average, MOTM, position, previous goals and position counts. The first also included profile details, passes/tackles made, success rates, red cards and clean sheets. No stable player ID observed. Keep the scopes separate. |
| `clubs/overallStats` for opponents | **Not requested since 2026-12-28**, because collection covers the intended club only. Earlier rows stay in `opponent_snapshots`. Their skill rating and totals may already include the match. |
| `manual:in_game` | Optional owner-supplied JSON. Tested synthetically. No intended-club baseline was available. |

## Refresh on the intended club

Run [the read-only inventory](../scripts/data_inventory.sql) with `psql -X -v ON_ERROR_STOP=1 -d clubmetrics -f scripts/data_inventory.sql`
using the correct connection settings. It groups by local club key, checks coverage and
anomalies, and reports normalized nulls and raw key presence. Keep the output private.
Inspect `status`, revisions, rejections and snapshot timing before using any period.
The query measures current stored rows. Rechecking raw-to-normalized equality after
corrections also requires [revision history](../ARCHITECTURE.md#persistence-rules).
