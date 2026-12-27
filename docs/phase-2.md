# Phase 2: judging foundation

**2026-12-27 · Phase 2B research can start after owner review, merge and passing CI on main.** The
[constitution](judging-constitution.md) governs evaluation. There is no scoring or ranking.
The [policy](../backend/app/judging/policy.toml) remains a proposal.

## Independent review

- Reviewed `b7722bc` against Phase 1 and the constitution. Fifteen regression cases
  failed on that checkout. Corrections on [PR #2](https://github.com/antranig8/club-metrics/pull/2)
  address stale classifications, incomplete rosters, temporal leakage, unsupported
  transitions and policy ambiguity. A populated synthetic Phase 1 database retained its
  match and club relationship through migration `0002`.
- Replayed every win/draw/loss string of lengths 1–8 with the test simulator. Of 73,812
  match positions each with complete counters and with a delayed reading followed by
  complete counters, rule version 3 retained the simulated phase in every case.
  Removing the middle game left all 63,972 remaining positions unresolved. These tests
  check the model's internal consistency. They cannot establish EA's actual rules.
- Two private manual backfills of the intended club returned the same recent league
  window and season totals. No duplicate records or conclusions appeared on repeat.
  The archive starts mid-season. The owner confirmed a promotion, but the exact match
  and the division-code mapping remain unverified. No historical phase was assigned.
- The larger samples below are **original research reports**. The underlying captures
  were unavailable for independent replay. Their rates should not be attributed to
  the revised classifier or treated as validation on the intended club.

## What it establishes

| Question | Answer stored | Certainty |
|---|---|---|
| Category | League, playoff or friendly | Verified only when both codes match the requested category |
| Completion | Completed, or which side did not finish | Verified when both DNF flags are present and consistent. EA does not say who left or why. |
| Phase before a league match | League, promotion or relegation | Inferred at best. Verified only by an owner's observation. |
| Effect on progression | Promoted, relegated, attempt failed or no change | Inferred at best |

Verified means EA or the owner stated it. Inferred means only one explanation fits the
tested rules. Ambiguous means several do, and the candidates are stored. Unavailable means
there was nothing to go on.

## How the phase is inferred

EA files promotion and relegation matches as ordinary league matches. The working model
uses season counters from `currentSeasonLeaderboard/search` under these hypotheses.

1. Wins add 3 points and draws 1, up to a threshold of 7 in EA's division code 6, then 9 more
   in code 5 and 12 more in code 4. Higher divisions were not observed.
2. At the threshold the promotion phase begins and points stop. One win promoted clubs from
   code 6. Code 5 took two in the few cases seen. For codes 4 and 5 the model allows
   either promotion or continued play after a win. Attempt losses start separately from league losses.
   The three-loss failure pattern is provisional. A mid-attempt start allows prior losses.
3. Outside the bottom division, three losses can start a relegation phase, in which a loss
   relegates the club.

| Check | Result |
|---|---|
| Complete seasons of 1 to 10 matches used to derive the rules, replayed to EA's exact points, promotions, relegations and division | 235 of 235 |
| Complete seasons in a later sample, with at most 6 clubs seen before | 52 of 53. The other lost 3 points for a failed attempt in code 5. |
| Counting 3 points per win and 1 per draw, on seasons that reached a promotion phase | 7 of 71 in the first group |
| Original inference on all 288 seasons | No contradictions. 1,492 of 1,510 matches had a single phase. |
| 66 clubs joined mid-season with one reading | Every phase ambiguous, as intended |
| Simulated seasons with delayed counters and missing matches | The true phase was never ruled out in 131,314 cases |

**Weak points.** Relegation rests on one complete season and five partial ones. The cost of
failing in code 5 varied, so the code allows 1 to 3 points. Recovery from relegation,
division codes 1–3 and later seasons lack validation. Transitions from unobserved
division codes remain unconstrained.

The counters say how many matches they include, not which. A reading last seen at least
an hour after a match can anchor that window, even if seen only once. The hour is an
assumption. Equal timestamps, disputed categories and known missing or rejected
matches cut the timeline, and nothing is inferred across a cut. Starting mid-season can
leave an entire window unresolved. Inference uses later results and observations. It is
retrospective. Do not feed it into a pre-match importance adjustment. A timestamped
owner observation can constrain a timeline. Only an explicit match statement verifies
its phase. Neither implies that a classification was known at kickoff.

## Participation

- **Zero seconds** came with rating 3.00 in the sample. It supplies no performance.
- **Possible early departures** (positive `userResult`, meaning unverified) were associated
  with missing statistics. In the original study, 187 of
  204 such rows had eight zero counts despite event activity. These counts cover goals,
  assists, shots, attempted and completed passes and tackles, and saves.
- **Named fields and events** agreed in 3,632 of 4,010 rows with playing time. 190 were
  withheld, 181 conflicted and 7 could not be checked. The revised report separates each
  comparison. Two zeros alone do not corroborate activity. A missing value cannot
  contradict an event. A conflict in one field does not invalidate the whole appearance.
- **Position** is EA's broad role for that match. Of 174 players with five or more matches,
  66 appeared in more than one role. EA gives no role timeline or preferred position.

## Event codes

`match_event_aggregate_*` holds `code:count` pairs without a published dictionary. The code
compares four statistics with EA's named fields. The original agreement estimates
conditioned on the other three agreeing and at least one nonzero value for the target.
The original calculation also coerced missing named values to zero for that check.
This selects easier cases. In the separate private check, conditioning hid every shot
discrepancy. Passing tolerance is diagnostic only. Agreement between fields from one
provider cannot validate either field against play.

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

**Phase 2B validation.** Collect paired, consented in-game screens and raw events for
multiple roles including keepers, defenders, position changes and interrupted games.
Predeclare mappings, then check fresh matches separately. Report exact agreement,
nonzero support, missingness and disagreements by role, including failures. Do not
substitute events for named fields or add correlated counters together.

## Other research

- [ProClubsTracker](https://proclubstracker.com) separates EA totals from modelled metrics,
  warns that its advanced figures can differ from the game, judges goalkeepers separately and
  shows data coverage. It publishes no event mapping. Those practices support this design. None
  of its formulas or code were used.
- [Community event research](https://github.com/Interactive-63/eafc-pro-clubs-api-research) and
  its [comparison with in-game screens](https://github.com/Interactive-63/eafc-pro-clubs-api-research/issues/1)
  supplied the candidates. Sources disagree on some codes. No licence is stated, so no data was copied.

## Competitive context

Human counts come from positive reported time. Unknown durations prevent an exact count.
Opponent rating is a separate later lookup. In 32 matches the
rating gap correlated with goal difference at 0.49, and the higher-rated side won 18 of 27
decisive matches. It may already reflect the outcome. The side with more people won
160 of 288 decisive matches. Neither figure establishes causal difficulty. Keep ratings
in post-match research only. No pre-match strength estimate is supplied.

## Decisions for approval

The [policy file](../backend/app/judging/policy.toml) covers dates, categories, duration
filters and minimum appearances. An approved
file requires those fields and rejects extra keys including weights. Its status is an
operator declaration. It cannot authorize policy. The other decisions below remain outside
configuration. Omitted filters are open in the preview. The appearance minimum does not
establish statistical sufficiency.

| Decision | Proposal | Reason |
|---|---|---|
| Evaluation period | **Undecided.** Prefer fixed UTC dates announced in advance, starting after reliable collection begins. | EA's season boundary is not exposed. Dates chosen afterwards could favor someone. |
| Friendlies | Exclude, but keep collecting | Opponents and stakes can be arranged. |
| Playoffs | Include | Competitive. Their stakes need a separate decision. |
| Forfeited matches | Test the proposed 2,700 seconds for both sides | The finish flags cannot establish who disconnected. Test how many valid appearances would be lost. |
| Partial participation | Test the proposed 900 seconds against alternatives | The longest reported playing time is only a proxy. Check role and disconnect bias near both duration cutoffs. |
| Withheld or conflicting statistics | Keep the field unresolved | Never turn missing data into a penalty or silently substitute events. |
| Minimum evidence | Test the proposed 10 appearances | Dependence across matches and role differences undermine a universal confidence claim. Measure sensitivity without rewarding volume. |
| Ambiguous phases | Preserve uncertainty | No stakes decision follows from an unknown phase. |
| Data sharing | Agree with the group before showing player data | Match exports include identities and opponent information. |

## Fairness checks before judging

- Measure missingness, conflicts and filter exclusions by role, playing time and match
  completion. The original sample averaged 7.6–7.7 for outfield ratings and 5.6 for
  keepers. Raw ratings need validation across roles and switches.
- Test identical performances with different attendance histories. Additional appearances
  can increase confidence. They must never earn merit by themselves.
- Separate individual contributions from team results. A goal may already affect the
  rating, result and promotion. A loss alone must never reduce individual merit.

## What still limits evaluation

- **The intended club needs paired observations.** Capture the screen before and after
  league matches, including time, division, points, remaining chances and phase.
- **Defenders and goalkeepers are scarce** at 201 and 91 of 4,010 rows. Role baselines need more.
  Named statistics say little about either role.
- **Hosted, uninterrupted collection is untested.** Matches outside EA's window of ten cannot
  be recovered.

**Owner input** includes in-game screens showing the phase before
league matches (see [the format](../README.md#in-game-observations)), performance screens for
the event check, usual positions if relevant to Article 2, and the decisions above.
