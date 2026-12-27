# Phase 2B: statistics validation

**2026-12-27 · Infrastructure ready. In-game evidence still to be collected.** The
[constitution](judging-constitution.md) governs evaluation. There are no scores, weights or
rankings. The result for each statistic is in the [statistical inventory](data-inventory.md).

## In short

- **Seven statistics are verified** inside EA's data: goals, assists, shots, passes attempted and
  completed, and tackles attempted and completed. Twelve more are inferred, 13 experimental and
  4 contradictory. Nothing is verified for goalkeepers.
- **EA's named totals can include AI teammates.** None of the sources reviewed explains this. Using
  the totals as they are would credit one person per match with work they did not do.
- **The remaining gap needs the game itself.** No amount of stored data can confirm a label. The
  [procedure](in-game-validation.md) starts with one match that should settle the largest question.

## EA adds the AI players to one person

In a club match, AI players fill the places nobody takes. They have no rows of their own. In the
stored matches, one person's named totals exceeded their own event counts by 18 to 87 completed
passes. Everyone else's agreed, apart from seven early leavers whose fields EA had zeroed.

| Test on 20 team sides | Result |
|---|---|
| Sides with AI players and nobody withheld: inflated rows per side | Exactly one, in 16 of 16 |
| The one side with eleven people | None |
| Team score equals people's goals plus the inflated row's surplus | 20 of 20. In three sides AI players had scored. |
| Surplus passes attempted against the number of AI players, 17 sides | Correlation 0.90, about 9 per AI player |
| Other rows with intact named fields: goals, assists, shots | 35/35, 26/26 and 56/56 exact |

The cause is **inferred**. EA documents nothing, and no screen has been compared yet.

**What is not settled.** How often it happens. Phase 2 counted 181 conflicts across roughly 610
sides, and the MIT project reported 4 unexplained rows among 59 in ten matches. Both are well below
one per side. Their data is not available here to compare. What decides who receives the surplus is
also unknown. It stayed with the same person in consecutive matches.

**Why it matters for judging.** The largest surpluses were 87 completed passes, 7 tackles, 5 shots,
3 goals and 2 assists. In this archive one regular member was affected in every match they played.
Crediting named totals would break Article 1. EA's rating may be affected too: 16 of the 17
inflated rows had a lower rating than a simple fit on the person's own events predicted, by 0.8 on
average. That fit used 91 unaffected outfield rows. It is exploratory, not part of `validate`, and
has other possible explanations.

**What the code does.** Such a row is marked `inflated`. A count is usable only if both sources
still agree on it. Otherwise both are listed as disputed, and neither is chosen.

## Community claims tested here

Sources: the MIT-licensed [fc27-clubs-api](https://github.com/1erkandogan/fc27-clubs-api) and the
[research project](https://github.com/Interactive-63/eafc-pro-clubs-api-research) it draws on,
including its issue threads, which correct both published tables.

| Claim | Result on stored rows |
|---|---|
| Treat EA's named fields as authoritative for totals | **Contradicted** for inflated and withheld rows |
| Tackles won and lost are 0 and 1 | **Contradicted.** Their sum equals EA's attempts in 23 of 85 sound rows. |
| 163 and 164 are dangerous and clean tackles, or failed and won | **Unresolved.** Their sum equals attempts in 10 of 85. |
| Shots off target are 14 + 19 | **Incomplete.** 26 of 27, and 27 of 27 with 47 and 167, as the issue thread proposes |
| 203 marks a goal type | **Contradicted.** It follows penalties won, as the issue thread later concluded. |
| Completed passes without a length or direction are unknown | **Mostly explained.** The breakdowns add up to completed plus offside passes in 111 of 116, against 96 without the offside ones. |
| 157 only partly counts attempted crosses | It equals completed plus failed crosses in 33 of 33. |
| Possession won and lost are 105 to 110 | **Contradictory.** The project's own screens matched 4 of 8 people. |

The offside-pass and cross relations were noticed in these same rows, so only fresh matches can
test them. The same holds for the explanation of inflated rows.

**ProClubsTracker** publishes no event mapping, minimum sample or treatment of early leavers on the
pages read. It offers second assists and completed dribbles as advanced statistics, labels its goal
and control figures as modelled, and judges keepers on saves and clean sheets. Its terms reserve
its analytics. Nothing was reused.

**Licences.** No code or data was copied. Names, tests and wording here are our own, and the
research project is credited as it asks. Its 51,395-row dataset has no licence, contains other
players' names, and is what the mappings were derived from, so it was not downloaded.

## What was built

| Part | Purpose |
|---|---|
| [Catalogue](../backend/app/judging/statistics.py) | One definition per statistic: source, status, family and the date it was declared. Reports carry its fingerprint. |
| `measure` in [participation](../backend/app/judging/participation.py) | Derives every statistic from the raw row on demand. Gives a value only when verified and undisputed. |
| [`validate`](../backend/app/judging/validation.py) | Repeats the tests above on whatever is stored, and compares in-game screens with both sources by role. |
| `baseline` files | Now accept screens. They stay append-only beside the API snapshots, so no migration was needed. |

- **Leakage.** Matches played before a mapping was declared are reported as exploratory. Only later
  matches test it. The blank form shows no EA counts. Statistics describe a finished match and must
  never feed a pre-match adjustment.
- **Double counting.** Each statistic belongs to a family. Interceptions, tackles and possession
  won overlap, as do goals, shots and shots on target.
- **Missing data** stays null, and an unreadable source is never read as zero.

## Checks for fresh matches

Written down before any new match was collected:

1. A side with eleven people for the whole match has no inflated row. A side with AI players has
   at most one.
2. The score equals people's goals plus the surplus, except after an own goal.
3. On the screen of an inflated player, passes match the event count and not the named total.
4. The relations listed in `validate` keep holding at their current rates.

A failure of the third means that events miss part of the person's match, and the explanation above
is wrong.

## Readiness for Phase 3

| Area | Ready | Reason |
|---|---|---|
| Evidence rules, periods, appearances, explanations | **Yes**, once the [Phase 2 decisions](phase-2.md#decisions-for-approval) are made | Independent of what event codes mean |
| Forwards and creative midfielders | Partly | Goals, assists, shots and passing are verified. Creation before the assist is not. |
| Defenders and holding midfielders | **No** | Only tackles are verified. Interceptions, blocks, aerials and possession are not. |
| Goalkeepers | **No** | One row in the archive, and it contradicts itself. |
| Comparing people across positions | **No** | Scoring today would reward attacking output, against Article 2. |

Design work can start. Scoring should wait for at least the first three capture priorities.

## Decisions for the owner

| Decision | Recommendation |
|---|---|
| Which count represents a person whose named totals are inflated or withheld | Use the event count once a screen confirms it for goals, assists, shots and passes. Until then, neither. |
| When a statistic becomes verified | The [29-comparison rule](in-game-validation.md#how-much-is-enough) |
| Use of EA's rating | Do not use it as a main measure while the effect of AI players is unexplained. |
| Recording the squad's screens | Get everyone's agreement first. |
