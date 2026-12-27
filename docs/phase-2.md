# Phase 2: judging foundation

**2026-12-27 · Ready for independent review.** The system can now say which matches and
performances are usable evidence, and how sure it is. It does not score or rank anyone.
The [constitution](judging-constitution.md) governs every choice below.

**Not yet confirmed in game.** All findings come from EA's API for public clubs. The
intended club's ID and in-game screens were unavailable.

## What it establishes

| Question | Answer stored | Certainty |
|---|---|---|
| Category | League, playoff or friendly, as requested from EA and cross-checked with its code | Verified |
| Completion | Completed, or which side forfeited | Verified. EA does not say who left or why. |
| Phase before a league match | League, promotion or relegation | Inferred at best. Verified only by an owner's observation. |
| Effect on progression | Promoted, relegated, attempt failed or no change | Inferred at best |

Verified means EA or the owner stated it. Inferred means only one explanation fits the
tested rules. Ambiguous means several do, and the candidates are stored. Unavailable means
there was nothing to go on.

## How the phase is inferred

EA files promotion and relegation matches as ordinary league matches. Its season counters
(`currentSeasonLeaderboard/search`) still reveal the phase, because points stop while a
promotion phase is played:

1. Wins add 3 points and draws 1, up to a threshold: 7 in EA's division code 6, then 9 more
   in code 5 and 12 more in code 4. Higher divisions were not observed.
2. At the threshold the promotion phase begins and points stop. One win promoted clubs from
   code 6. Code 5 took two in the few cases seen. Three losses ended an attempt and cost a point.
3. Outside the bottom division, three losses can start a relegation phase, in which a loss
   relegates the club.

| Check | Result |
|---|---|
| Complete seasons of 1 to 10 matches used to derive the rules, replayed to EA's exact points, promotions, relegations and division | 235 of 235 |
| Complete seasons in a later sample, with at most 6 clubs seen before | 52 of 53. The other lost 3 points for a failed attempt in code 5. |
| Counting 3 points per win and 1 per draw, on seasons that reached a promotion phase | 7 of 71 in the first group |
| Shipped inference on all 288 seasons | No contradictions. 1,492 of 1,510 matches had a single phase. |
| 66 clubs joined mid-season with one reading | Every phase ambiguous, as intended |
| Simulated seasons with delayed counters and missing matches | The true phase was never ruled out in 131,314 cases |

**Weak points.** Relegation rests on one complete season and five partial ones. The cost of
failing in code 5 varied, so the code allows 1 to 3 points. Recovery from a relegation phase,
the top division and later seasons are unknown. In these cases the result stays ambiguous.

The counters say how many matches they include, not which. They are trusted once they stay
unchanged for an hour after the last match. That hour is an assumption. Missing or rejected
matches cut the timeline, and nothing is inferred across a cut. **Collect continuously, from
the start of a season if possible.** A club joined mid-season stays ambiguous until its
counters reveal a transition.

## Participation

- **Zero seconds** always came with rating 3.00. It is recorded as not played, not as a bad game.
- **Early departures** (`userResult` other than 0, an inferred meaning) hid statistics: 187 of
  204 such rows had every named count at zero while events recorded passes, shots or goals.
- **Named fields and events** agreed in 3,632 of 4,010 rows with playing time. 190 were
  withheld, 181 conflicted and 7 could not be checked. Each row carries this status, so
  a false zero is never taken as a poor performance.
- **Position** is EA's broad role for that match. Of 174 players with five or more matches,
  66 appeared in more than one role. EA gives no role timeline or preferred position.

## Event codes

`match_event_aggregate_*` holds `code:count` pairs without a published dictionary. The code
uses only the four statistics that reproduce EA's own named fields. Agreement is measured on
rows where the other three agreed.

| Statistic | Codes | Agreement |
|---|---|---:|
| Goals | 214 | 1,690 of 1,690 |
| Assists | 11 | 1,402 of 1,403 |
| Shots, on and off target | 217 + 218 | 2,777 of 2,784 |
| Completed passes, including offside | 215 + 153 | 3,634 of 3,737 within two |

These could improve positional fairness but are **not used**, because no named field can
confirm them. The meanings are community claims. Only their plausibility was tested here.

| Candidate | Code | Value for judging | Evidence so far |
|---|---|---|---|
| Interceptions | 6 | Defensive work | Average per full match: defenders 2.6, forwards 1.0. A third party's in-game screens matched. |
| Second assists | 115 | Build-up play | At or below assists in 580 of 610 sides. Third-party screens matched. |
| Dribbles completed | 174 | Ball progression | Third-party screens matched. |
| Defensive aerials | 266 | Defensive work | Defenders 1.3, forwards 0.1 |
| Possession won, by third | 108 to 110 | Pressing and defending | In-game totals matched for only 4 of 8 players |
| Fouls | 2, 3, 4 | Discipline | Fouls committed and won by opposing sides correlated at 0.70 |
| Blocks | 5 | Defensive work | Uncertain even among community sources |

Tackle attempts as codes 0 + 1 or 163 + 164 were tested and **rejected**. No source was found
for expected goals, key passes, duels won, or shot and position maps.

**To confirm a candidate**, compare in-game performance screens with the stored events for
about ten matches. Include defenders, a goalkeeper and several nonzero values per code.

## Other research

- [ProClubsTracker](https://proclubstracker.com) separates EA totals from modelled metrics,
  warns that its advanced figures can differ from the game, judges goalkeepers separately and
  shows data coverage. It publishes no event mapping. Those practices support this design. None
  of its formulas or code were used.
- [Community event research](https://github.com/Interactive-63/eafc-pro-clubs-api-research) and
  its [comparison with in-game screens](https://github.com/Interactive-63/eafc-pro-clubs-api-research/issues/1)
  supplied the candidates. Sources disagree on some codes. No licence is stated, so no data was copied.

## Competitive context

Each match reports human players per side and the opponent's skill rating. In 32 matches the
rating gap correlated with goal difference at 0.49, and the higher-rated side won 18 of 27
decisive matches. The rating was read afterwards, so it already contains the result, and the
sample is small. Treat it as a modest signal. The side with more people won 160 of 288 decisive
matches. EA serves only current ratings, so the collector now records each opponent once, within 24 hours.

## Decisions for approval

The [proposed policy](../backend/app/judging/policy.toml) can be changed without code. Every
report states its fingerprint, the rule version and an input fingerprint. An approved policy
must decide every item, and the file rejects weights.

| Decision | Proposal | Reason |
|---|---|---|
| Evaluation period | **Undecided.** Prefer fixed UTC dates announced in advance, starting after reliable collection begins. | EA's season boundary is not exposed. Dates chosen afterwards could favor someone. |
| Friendlies | Exclude, but keep collecting | Opponents and stakes can be arranged. |
| Playoffs | Include | Competitive. Their stakes need a separate decision. |
| Forfeited matches | Count from 2,700 seconds of match clock, for both sides | Keeps real performances without rewarding early exits. |
| Partial participation | Count from 900 seconds and weight by time played | Only 45 of 4,010 appearances were shorter. Early departures are always shown, so leaving cannot hide a bad game. |
| Withheld or conflicting statistics | Never treat as zero. Use the corroborated events, or leave the statistic out. | Prevents false zeros. |
| Minimum evidence | 10 counted appearances, with uncertainty shown | A player's rating varied by about 0.86 between matches, so a ten-match average is uncertain by about 0.27. The spread between players was 0.71. |
| Ambiguous phases | Treat as ordinary league matches until confirmed | Avoids rewarding a guess. |
| Data sharing | Agree with the group before showing player data | Private data |

## Recommendations for scoring

No formula or weights are proposed yet. When enough data exists:

1. **Compare players per role and match, then combine across roles** by time played. Playing
   out of position is then judged against that position.
2. **Test EA's rating before relying on it.** Average ratings were 7.6 to 7.7 for outfield
   roles but 5.6 for goalkeepers, so raw averages would shut goalkeepers out.
3. **Shrink small samples toward the role average** and show a range instead of adding points
   for volume.
4. **Bound context and team bonuses.** Base importance on the phase before the match. Do not
   reward both a goal and the rating, result and promotion it already influenced.
5. **Test each method** on past data for role bias, exploits and stability before approval.

## What still limits evaluation

- **The intended club has not been collected.** Its ID, a baseline and in-game observations
  are needed.
- **Defenders and goalkeepers are scarce**: 201 and 91 of 4,010 rows. Role baselines need more.
  Named statistics say little about either role.
- **Hosted, uninterrupted collection is untested.** Matches outside EA's window of ten cannot
  be recovered.

**Needed from the owner:** the club ID and platform, in-game screens showing the phase before
league matches (see [the format](../README.md#in-game-observations)), performance screens for
the event check, usual positions if relevant to Article 2, and the decisions above.
