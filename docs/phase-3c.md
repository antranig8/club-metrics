# Phase 3C: candidate method and corrected calibration

**2026-12-28 · Closed as a synthetic-only foundation.** Candidate `synthetic-3c-v5` was corrected after
two independent reviews. A final independent check closed every finding at
[`b4b7251`](https://github.com/antranig8/club-metrics/commit/b4b72517aa4a9fe2fdc2e5797a5632aee1e3e7b4), and
that commit was merged in [PR #22](https://github.com/antranig8/club-metrics/pull/22). **The scoring gate
remains closed.** [Unmet requirements](#requirements) and [missing evidence](#evidence-still-needed)
carry over to the [archive work](phase-3b.md#archive-first). The [approved
decisions](judging-methodology.md#approved-decisions) govern. Every number below is an experimental
input or result from invented windows. None is recommended, approved or a prediction for this club.
No stored match enters these experiments.

## Summary

- **Merit now names the leader first.** Thin or missing evidence can withhold the award. It can no
  longer hand it to someone with lower merit.
- **The target is what people did in the window,** not how good they are. A strong month counts as a
  strong month. Only errors in the record are treated as errors.
- **The simplest workable rule won.** Tuned to the same rate of false separations, version 3's model of
  the group resolves 22% of the clear cases and a margin for recording errors 55%. The margin was
  told how large the errors are, and nobody has measured that for real matches. If they are twice as
  large as declared, two people who did the same are told apart in 14–28% of windows.
- **More matches do not repair wrong weights.** Confirmed leaders are then wrong in 5% of cases with 24
  matches and 8% with 60.
- **Not solved:** what each role's work is worth, references for rare roles, a gain from stopping
  after a strong run, padded statistics, and losses without a trace.
- **Withdrawn:** version 3's recommended settings, its accepted risks of 20% and 10%, and its claims
  that thin records, stopping, known losses and fairness between positions were solved.

## The method

The [code](../backend/app/judging/method.py) is pure functions. Every undecided number must be supplied,
and only synthetic identifiers are accepted. One method serves both awards.

1. **A match result.** Each statistic validated for whoever was controlled is compared with what the
   role is expected to produce in the time played, in units of its normal spread. The role's weights
   give one average, capped once. Unreadable statistics are left out, never set to zero.
2. **Merit.** The average result over the time played, plus context, cover and achievement within one
   shared limit. Whoever has the highest merit is the leader, qualified or not.
3. **Gaps.** Every unreadable value and all [unmeasured work](#unmeasured-and-unvalidated-work) is set
   against the leader and for every rival at once. A wholly lost match could have been anything up to
   the cap, and time on ANY could have helped or hurt. If anyone could then lead, the result is
   undetermined.
4. **Evidence.** A leader needs enough [independent playing time](#enough-evidence) and enough of the
   role readable. Otherwise the lead stays provisional.
5. **Margin.** The remaining lead over every rival must exceed a margin for errors in the record,
   weighted by stakes as merit is, and in the reference of every role played or possibly played.
   Errors of two people are added, because credit wrongly given to one teammate may be taken from
   the other.
6. **Outcome.** [Confirmed, provisional or undetermined](judging-methodology.md#outcomes), with the
   lead shown and the lead needed against each rival. Frozen alternatives can only weaken it.

## What the review changed

The reviewer's scripts gave the same results here on `ef7c9ef`. The counterexamples are now [regression
tests](../backend/tests/test_method.py), on the original seeds where they had one.

| Finding | Correction |
|---|---|
| A better guest was passed over for a regular | The guest leads provisionally and nobody is confirmed |
| An unreadable rival did not prevent an award | Every rival's range is tested first, readable or not |
| Steady teammates qualified a guest after a tenth of a match | Only a person's own time counts |
| A defender read only as a finisher was qualified | Enough of the role's weight must be readable |
| Correct meant most able | Correct means the best real window. Recording errors are generated separately. |
| Hiding poor matches created 17 new confirmations | [None](#missing-and-lost-evidence). A test covers any person, or everyone, and several amounts. |
| A lone keeper set the standard they were judged by | [References](#role-references) that contain anyone being compared are refused |
| One poor match was charged up to eight times | The deduction is removed. [Consistency](#consistency) stays open. |
| Less own time on ANY could only help | The range opens both ways, statistic by statistic |
| Renamed evidence, `Rating` and `MOTM` passed | Actions are numbered events. One spelling per statistic. EA's rating and man of the match are refused under the known spellings, which a new alias could still evade. |
| Unmeasured work was not disclosed | It is named with every result and tested. It cannot be left empty. |
| The controller check broke ties and dropped zeros | [Corrected](phase-3b.md#2-personal-attribution), and its earlier figure withdrawn |

**The re-review of `d579e43`** confirmed these and found four gaps. Its reproductions gave the same
results here, and `test_rereview_…` covers each. The rest of the method is unchanged.

| Finding | Correction |
|---|---|
| Losing every match in a second role removed that role's uncertainty, and could confirm a leader | A lost match keeps its role, or may be any role if that is lost too. The reference error uses the largest difference the gaps allow, and a possible role without a reference defers. Roles with nothing readable are named beside the result. |
| Decisive matches moved merit and not the margin | The recording error is taken for the plain and the weighted average, and the larger counts |
| The text `"false"` passed as a complete match list, and the declaration was not saved | Only a real yes or no is accepted. It is saved and fingerprinted with the window. It remains a declaration that nothing here checks. |
| The reference experiment named leaders by its own shortcut | Every count now comes from the method's verdict |

Stakes nobody recorded are treated cautiously. If none were, the margin grows by the full weight of a
decisive match, 1.5 here. In the reviewer's example, one decisive session really adds 1.5%. Recording
stakes before kickoff avoids the difference.

## Scenario settings

These are test inputs, not proposals.

| Setting | Value | Setting | Value |
|---|---|---|---|
| Role weights | 6 for the core, 2 for support, 1 for the rest | Unmeasured work moves merit by | ±0.05 |
| Cap per match | 3 role spreads | Enough evidence | 6 independent matches, 75% of the role readable |
| Decisive match | Weight 1.5, at most ±0.1 | Recording error of a match | 0.5, plus 0.25 shared by a session |
| Cover, achievement, all with context | 0.05, 0.05, 0.15 | Plausible gap in one statistic | ±1 spread |
| Least own-pro time on ANY | 80% | Margin | 1.645 or 1.282 combined errors |
| Likeness of matches in one session | 0.3 | | |

Ten players in ordinary roles, 24 matches each in sessions of four, 1,000 windows per row, levels with
a standard deviation of 0.5, and exactly known role references unless stated. *Wrong* means someone
else really had the better window, with a 95% interval in brackets. A *clear case* is a real lead of
at least 0.3, chosen before the runs and open to [your view](#decisions-for-the-owner).

## Results

### How windows end

| Window | Undetermined | Provisional | Confirmed, 1.645 | Wrong | Clear cases resolved | Confirmed, 1.282 | Wrong |
|---|---|---|---|---|---|---|---|
| 8 matches each | 100% | 0% | 0% | 0 of 0 | 0% | 0% | 0 of 0 |
| 12 matches each | 21.7% | 69% | 9.3% | 0 of 93 (0.0–4%) | 20.8% | 14.8% | 0 of 148 (0.0–2.5%) |
| 24 matches each | 24.2% | 60.6% | 15.2% | 0 of 152 (0.0–2.5%) | 36.6% | 21.2% | 0 of 212 (0.0–1.8%) |
| 60 matches each | 25.8% | 48.4% | 25.8% | 0 of 258 (0.0–1.5%) | 65.5% | 33.1% | 0 of 331 (0.0–1.1%) |
| 24, valued by unknown weights | 21.9% | 59.7% | 18.4% | 9 of 184 (2.6–9%) | 31.3% | 26.5% | 29 of 265 (7.7–15.3%) |
| 24, role references from 100 outside matches | 21.4% | 73.7% | 4.9% | 2 of 49 (1.1–13.7%) | 11.4% | 10.5% | 6 of 105 (2.6–11.9%) |

**Two findings limit all others.** Role references estimated from 100 outside matches remove two
thirds of the awards. And if football values work differently than the weights assume, confirmed
leaders are wrong 5% of the time at the strict margin and 11% at the looser one. That grows
[with more matches](#unmeasured-and-unvalidated-work). The margin does not cover it.

### Two people who did the same

| Real difference | Their errors | As declared: 1.645 | 1.282 | Twice as large: 1.645 | 1.282 |
|---|---|---|---|---|---|
| None | Unrelated | 0.2% | 2.7% | 13.9% | 22.7% |
| None | One's gain is the other's loss | 3.2% | 8.4% | 28.1% | 38.4% |
| 0.1, wrong one confirmed | Unrelated | 0 of 13 | 1 of 38 | 42 of 157 | 74 of 247 |
| 0.1, wrong one confirmed | One's gain is the other's loss | 5 of 46 | 18 of 114 | 102 of 286 | 142 of 391 |

Close calls stay hard. Among people 0.1 apart whose credit is swapped, one confirmation in nine names
the wrong one even with correct errors. Few of them are confirmed at all.

### Simple against complex

Every rule uses the same merit and limits on evidence. Each limit was set on separate windows so that
people who did the same are separated in at most 10%, however their errors are related.

| Rule | Same work, others with 12 or 48 matches: separated | 24 each: clear cases resolved | Wrong | 12 or 48 each: resolved | Unknown weights: wrong |
|---|---|---|---|---|---|
| One fixed lead for everyone | 22.8% | 54.6% | 1 of 248 (0.1–2.2%) | 55.5% | 36 of 297 (8.9–16.3%) |
| Match-to-match variation as error | 9.3% | 49.4% | 2 of 221 (0.2–3.2%) | 40.5% | 29 of 269 (7.6–15.1%) |
| Version 3: model of the group | 5.7% | 21.6% | 0 of 90 (0.0–4.1%) | 22.4% | 9 of 140 (3.4–11.8%) |
| Errors of the record, averaged out | 9.6% | 54.6% | 1 of 248 (0.1–2.2%) | 46.5% | 36 of 297 (8.9–16.3%) |
| **Errors of the record, added** | 9.6% | 54.6% | 1 of 248 (0.1–2.2%) | 48.2% | 36 of 297 (8.9–16.3%) |

- **A fixed lead for everyone** is simplest and works while records are equal. With unequal records it
  separates equals twice as often as intended, so it is not enough.
- **A margin for recording errors** holds in both cases and resolves the most of the rules that do.
  Adding or averaging out two people's errors hardly differs once calibrated. Adding is kept because
  it holds at the declared size without tuning. **The comparison favors this rule:** it is given the
  exact size of the errors, and the others are not.
- **Match-to-match variation** needs no measured errors. It also contains them, as long as they are
  independent, so it is the fallback until they are measured.
- **The group model** is the most complex and resolves the least. It is wrong less often under unknown
  weights because it confirms half as much. It is removed.

On the reported windows every rule separates 11.5–11.8% with equal records, slightly over the 10% it
was tuned to.

**On the reviewer's own windows,** generated by code this work did not touch (seeds 10000–10999):

| 1,000 windows each | Version 3 | Reviewer's baseline | Versions 4 and 5 |
|---|---|---|---|
| Varied: confirmed, wrong | 90, 0 | 112, 0 | 149, 1 |
| Exactly level: separated | 42 | 16 | 5 |
| Exactly level, errors correlated −0.8: separated | 120 | 75 | 36 |
| 0.1 apart, errors correlated −0.8: confirmed, wrong | 154, 35 | 78, 16 | 53, 9 |
| Varied, errors twice as large as declared | 39, 0 | 58, 1 | **173, 17** |

The last row is the price. The other two rules see larger errors in the results themselves. This one
trusts the declared size. Declared correctly, it confirms 21 with none wrong.

### Thin records

Ten regulars with 24 matches each, and guests.

| Guests | A guest leads | Confirmed | Confirmed if guests could not object | Of those, someone else was better |
|---|---|---|---|---|
| None | | 15.2% | 15.2% | 0% |
| 1 with 1 match | 24.3% | 7.8% | 16.3% | 16% |
| 3 with 1 match | 56.8% | 2.4% | 16.0% | 37% |
| 3 with 4 matches | 43.5% | 4.8% | 16.0% | 26% |
| 1 with 1 match, unreadable | 0% | 0% | 16.3% | 16% |

Decisions 1 and 15 together let a guest hold up an award they cannot win. That is the strict reading,
and it is [your decision](#decisions-for-the-owner) whether it is meant.

### Enough evidence

Matches of one session are alike, so a session of four full matches counts as about two. At the
scenario's six independent matches a person needs this many:

| Played | 1 per session | 2 | 4 | 8 |
|---|---|---|---|---|
| Full matches | 6 | 8 | 11 | 17 |
| Half matches | 11 | 12 | 16 | 22 |

**Any such limit implies some least amount of play,** although it is no count of appearances or share
of the club's matches. Eight matches in two sessions are never enough here.

**Short records still lead too often.** Averages of fewer matches swing further. Among equally able
people, those with 24 matches lead 73% of the time against others with 60 (fair 50%). Someone who
stops at 16 after a strong run leads 16.4% instead of 9.9%. With two level leaders, confirmations of
either rise from 17.9% to 21.8%. None of these awards is wrong about the window as played. That
follows from judging only actual appearances, and no evidence limit removes it.

### Missing and lost evidence

One of two level leaders loses some of 24 matches. Before that they are confirmed in 10.6%.

| They lose | Known? | They lead | They are confirmed | New confirmations in 1,000 |
|---|---|---|---|---|
| 1 weakest | Yes | 58.7% | 6.4% | **0** |
| 3 at random | Yes | 50.8% | 0.3% | **0** |
| 3 weakest | Yes | 72.3% | 2.6% | **0** |
| 8 weakest | Yes | 91.9% | 0% | **0** |
| 8 weakest, for everyone | Yes | 89.9% | 0% | **0** |
| 8 weakest | No trace | 91.9% | 49.7% | 391 |
| 8 weakest, for everyone | No trace | 89.9% | 46.4% | 358 |
| 8 weakest | No trace, but the list is declared incomplete | 91.9% | 0% | **0** |

These rows have one role per person and exactly known references. [Tests](../backend/tests/test_method.py)
add mixed roles, uncertain references, stakes, and a forgotten role or stakes, for one person and for
everyone. **No known loss created a confirmation in any of them.** That claim covers wholly lost
matches with an empty appearance in their original place for everyone who may have played. A single
lost statistic is covered only while its value stays inside the declared gap.

### Role references

One person is a full spread better than nine equals, which does not always give them the best window.
The club's style moves each role by 0.3. Each lead rate rests on 500 windows.

| Who sets the standard | Outside matches | Forward leads, confirmed | Midfielder | Defender | Goalkeeper | Ten equals: the only keeper (fair 10%) | Wrong |
|---|---|---|---|---|---|---|---|
| Known exactly |  | 92%, 44% | 92%, 44% | 94%, 46% | 92%, 46% | 12%, 0% | 0 of 904 (0.0–0.4%) |
| Outsiders and everyone at the club, as in version 3 | 10 | 86%, 5% | 86%, 9% | 78%, 0.8% | 21%, 0% | 6%, 0% | 1 of 77 (0.2–7.0%) |
| **Outsiders only** | 10 | 59%, 3% | 60%, 3% | 60%, 4% | 60%, 3% | 28%, 0.4% | 0 of 66 (0.0–5.5%) |
| **Outsiders and one club member not compared** | 10 | 73%, 9% | 75%, 9% | 71%, 9% | 71%, 11% | 19%, 0.4% | 4 of 195 (0.8–5.2%) |
| Outsiders and everyone at the club, as in version 3 | 100 | 85%, 12% | 84%, 14% | 83%, 9% | 65%, 1% | 12%, 0% | 0 of 179 (0.0–2.1%) |
| **Outsiders only** | 100 | 79%, 11% | 74%, 10% | 78%, 12% | 72%, 11% | 19%, 0.4% | 0 of 225 (0.0–1.7%) |
| **Outsiders and one club member not compared** | 100 | 82%, 15% | 79%, 13% | 79%, 18% | 77%, 18% | 20%, 0.4% | 3 of 327 (0.3–2.7%) |

- **An excellent player now leads, and is confirmed, about equally often in every role.** The keeper no
  longer pays for being the only one.
- **The opposite problem remains.** A poorly known standard is off by chance, so an ordinary keeper
  leads two to three times too often. The margin includes this error, so that keeper is
  confirmed in at most 0.4% of windows. Do not show a leader across roles until references are much
  better known.
- **Leaving out only the person judged** gives similar results (76–82% with 100 outside matches). It
  also holds two people in one role to different standards, so it was not built.

This keeps the hybrid of decision 16. At this club, nearly everyone is being compared, so its own
evidence can contribute little. A role without independent support stays undetermined across roles.

### Role weights

Someone a full spread better, valued by weights the method does not know: all work counts, the core
counts one to eight times as much, and off-ball work and a keeper's tackles go unseen.

| Weights | Forward leads, confirmed | Midfielder | Defender | Goalkeeper | Wrong |
|---|---|---|---|---|---|
| Equal weights | 71.2%, 31.4% | 69.6%, 26.3% | 80%, 40.3% | 80.4%, 44.6% | 66 of 1503 (3.5–5.5%) |
| Role's own work only | 64%, 18.8% | 70.7%, 24.3% | 64.3%, 20.9% | 55.6%, 13.4% | 46 of 864 (4.0–7%) |
| 3 for each core domain | 69.7%, 25.5% | 68.4%, 23.9% | 78%, 37.4% | 75.1%, 34.7% | 28 of 1283 (1.5–3.1%) |
| **6 for the core** | 71.6%, 27.2% | 70.7%, 25.2% | 70.9%, 27.3% | 67.6%, 24.4% | 33 of 1121 (2.1–4.1%) |

The scenario's weights are the most even, at 68–72% in every role. Equal weights favor defenders and
keepers, and judging only a role's own work holds keepers back. **This is evidence about invented
football only.** It shows that the choice of weights decides who leads, not which weights are right.

### Unmeasured and unvalidated work

60 matches each, valued by the same unknown weights.

| Not validated | Unmeasured work may move merit by | Undetermined | Confirmed | Wrong | Clear cases resolved |
|---|---|---|---|---|---|
| Nothing | ±0.01 | 4.4% | 39.6% | 46 of 396 (8.8–15.1%) | 61.2% |
| Nothing | ±0.05 | 22.4% | 31.2% | 26 of 312 (5.8–11.9%) | 52.2% |
| Nothing | ±0.1 | 43.9% | 23.1% | 13 of 231 (3.3–9.4%) | 42.4% |
| Nothing | ±0.2 | 68.8% | 10.5% | 2 of 105 (0.5–6.7%) | 22% |
| Possession | ±0.05 | 95.4% | 0.7% | 0 of 7 (0.0–35.4%) | 1.6% |
| Defending | ±0.05 | 95.4% | 1.1% | 0 of 11 (0.0–25.9%) | 2.5% |
| Goalkeeping | ±0.05 | 71.1% | 8.9% | 3 of 89 (1.2–9.4%) | 17% |

**More matches do not cure wrong weights.** Among confirmed leaders 8% are wrong here, against 5% with
24 matches, because the margin for recording errors shrinks and the error in the weights does not. A
wider allowance for unmeasured work trades awards for safety. If possession or defending is not
validated, almost nothing can be confirmed. That is a finding about the evidence, not a reason to
leave the gap out.

### ANY and lost opportunity

The best of ten players controls others and loses some own-pro actions.

| Actions lost | On ANY recorded, loss tested | They lead | They are confirmed | Someone else is confirmed | Undetermined |
|---|---|---|---|---|---|
| None | No | 84.7% | 33.8% | 0.3% | 15.1% |
| 10% | No | 41.6% | 2.4% | 2.4% | 30.5% |
| 20% | No | 3.3% | 0% | 5.0% | 34.8% |
| None | Yes, up to 20% | 84.7% | 33.7% | 0% | 23.6% |
| 10% | Yes, up to 10% | 41.6% | 2.4% | 0.3% | 60.6% |
| 20% | Yes, up to 20% | 3.3% | 0% | 0.3% | 90.5% |

Recording who was on ANY prevents most wrong awards and costs the controller almost nothing. It cannot
restore the lead, and decision 17 rules out compensation. A loss above the tested size still misleads.

### Consistency

| Results in 24 matches | Average | First, middle, last third | Version 3 would also deduct |
|---|---|---|---|
| Steady | 0 | 0, 0, 0 | 0 |
| Every other match poor | 0 | 0, 0, 0 | 0 |
| Poor first third | 0 | −1, +0.5, +0.5 | 0.19 |
| Poor middle third | 0 | +0.5, −1, +0.5 | 0.32 |
| Poor last third | 0 | +0.5, +0.5, −1 | 0.19 |

The old deduction depended on where the slump fell, and charged one bad match 0.02 at the edge of 16
and 0.14 in the middle. The average treats every match once, never forgets a slump and has no recency.
**It does not separate a steady window from a slump offset by later peaks.** The course shows the
difference without moving merit. Whether that is enough for decisions 3 and 19 is an owner decision.

### Secondary influence

Someone with every secondary credit leads one rival, and in brackets is confirmed.

| Limits: context, cover, achievement, together | Equal rival | Better by 0.25 | By 0.5 | By 1.0 |
|---|---|---|---|---|
| None | 49% (9%) | 25% (2%) | 9% (0.2%) | 0.2% (0%) |
| 0.1, 0.05, 0.05, 0.15 | 66% (18%) | 40% (6%) | 16% (1%) | 1% (0%) |
| 0.1, 0.1, 0.1, 0.3 | 78% (30%) | 52% (10%) | 28% (3%) | 3% (0%) |
| 0.3, 0.2, 0.2, 0.7 | 92% (51%) | 74% (26%) | 49% (9%) | 8% (0.2%) |

Doubt about an extra now reaches the comparison, and every result names who would lead without any.

### If the assumptions are wrong

| Case | Same work, errors swapped: separated | Confirmed | Wrong | Clear cases resolved |
|---|---|---|---|---|
| As assumed | 3.2% | 15.2% | 0 of 152 (0.0–2.5%) | 36.6% |
| Extreme matches more common | 4.3% | 13.7% | 0 of 137 (0.0–2.7%) | 33.2% |
| One match per session | 3% | 19.9% | 0 of 199 (0.0–1.9%) | 51.4% |
| Eight matches per session | 4.6% | 12.7% | 1 of 127 (0.1–4.3%) | 26.9% |
| Players differ half as much | 3.2% | 5.2% | 1 of 52 (0.3–10.1%) | 19.9% |
| Players differ twice as much | 3.2% | 34.4% | 0 of 344 (0.0–1.1%) | 57.6% |
| Errors twice as large as declared | 28.1% | 15.8% | 7 of 158 (2.2–8.9%) | 30.8% |
| Same, and declared | 4% | 1.8% | 0 of 18 (0.0–17.6%) | 4.5% |
| Forwards' spread set 20% too low | 7.9% | 17.8% | 2 of 178 (0.3–4%) | 40.1% |
| Statistics rise and fall together | 4% | 16% | 0 of 160 (0.0–2.3%) | 39.7% |
| Rare actions, at most one or two a match | 3.4% | 12.7% | 0 of 127 (0.0–2.9%) | 31.9% |
| Roles change every other session | 3.1% | 15.1% | 0 of 151 (0.0–2.5%) | 36.6% |
| One pads safe passes by half a spread | 17.1% | 15.8% | 4 of 158 (1.0–6.3%) | 35.3% |
| By a full spread | 54.2% | 20.6% | 23 of 206 (7.6–16.2%) | 31.8% |

**Padding works.** In the last two rows one of the pair pads. Safe passes that inflate the record and
help nobody mislead the method, because it sees counts and not their value. That needs better
statistics, not another rule.

## Evidence still needed

None of this can be decided or simulated. Until it exists, real input stays undetermined.

| Evidence | Why | Where |
|---|---|---|
| Size of recording errors, per match and shared by a session | The margin is made of them | [3B.2](phase-3b.md#2-personal-attribution) |
| Whose actions a statistic counts, with and without ANY | Nothing is validated yet | [3B.2](phase-3b.md#2-personal-attribution) |
| Who was on ANY, recorded separately | It cannot be guessed from the counts | [3B.2](phase-3b.md#2-personal-attribution) |
| Statistics for defending and goalkeeping | Without them those roles cannot win | [3B.3](phase-3b.md#3-defending-and-goalkeeping) |
| Role references from people not being compared, defenders and keepers first | They limit awards more than the method does | [3B.5](phase-3b.md#5-role-norms) |
| A complete match list | Losses without a trace decide awards | [3B.7](phase-3b.md#7-lost-evidence-and-continuity) |
| What different work is worth, and how far unmeasured work could move merit | Wrong weights make 5% of confirmed leaders wrong at 24 matches and 8% at 60 | New, needs video |

## Decisions for the owner

Details are in the [methodology](judging-methodology.md#owner-decisions-still-open). Only the first
three shape the method. Numbers can wait for the evidence.

1. **Can someone who cannot win hold up an award?** Kept strict for now.
2. **Is a least amount of independent playing time acceptable** under decision 4, knowing that short
   strong records still lead more often?
3. **Does the average with the course beside it satisfy sustained excellence,** or must a slump cost more?
4. **Later:** how often may equals be told apart by mistake, per month and per year, and which real lead
   must the method be able to resolve?

## Requirements

| [Requirement](judging-methodology.md#what-3c-must-show) | Result |
|---|---|
| Fair by role | **Not met.** Results are even for excellent players, but ordinary players in rare roles lead too often. References and weights remain open. |
| Fair by attendance | **Not met** for the shown leader. Rarely confirmed. |
| No gain from stopping | **Not met** |
| No gain from losing records | Met in the tested cases for whole known matches. For a single lost statistic only while its value stays inside the declared gap. **Not met** without a trace, so an incomplete list confirms nobody. |
| No bonus for more cover or achievement | Met. One fully credited action can still earn the whole limit. |
| Repeats, corrections, order, names, states | Met in tests |
| Work through other characters | Changes nothing. Lost opportunity is **unresolved**. |
| Slumps | **Open**, see [consistency](#consistency) |
| Context and limits | Met. Sizes open. |
| Role switches, early exits, correlated and rare statistics, session errors, swapped credit | Simulated |
| Padded statistics | **Not met** |
| Not covered | Control changes within a match, AI play after an exit, wrong role labels, mistakes with real costs |

## Limits

- Except under *unknown weights*, the invented truth uses the method's own role weights and cap. Those
  results show how the method handles errors, not whether it values the right work.
- The comparison of rules shares one merit and exchanges only the margin. It is no replay of version 3.
- Invented errors are normal and as large as declared unless stated. Real ones may be neither.
- The method selects no club, dates or match category. It assumes admitted matches, correct roles and
  declared stakes. The pilot exclusion stays in
  the [policy](../backend/app/judging/policy.py). A real adapter would need match, window and source
  identity, a catalogue of allowed statistics, and review of every numbered action. A label or an
  event number proves no attribution.
- A fingerprint identifies inputs and cannot rebuild them. Keep the inputs, earlier revisions, rules and
  code version together.
- Uncertainty about stakes is tested only when they are unknown.
- If club evidence for a reference came from the same window, losing other people's records could move it.

## Reproduce

```sh
uv sync --locked
uv run --frozen python scripts/synthetic_method.py
uv run --frozen python scripts/synthetic_method.py outcomes losses
```

Limits are tuned on seeds 50000–50999 and everything is reported on 100000–100999, with Python 3.12.14.
The full set took 13 to 20 minutes on ten processes. Every results table was regenerated with version 5
and checked against this report number by number. Rows about version 3 rebuild its rule for comparison.
The reviewer's own windows come from the reviewer's script and give versions 4 and 5 the same result.

## Earlier versions

Kept for the record. Their methods, settings and results are superseded. Do not cite them as current.

| Version | Report | What no longer holds |
|---|---|---|
| 2 | [`8bbc8d1`](https://github.com/antranig8/club-metrics/blob/8bbc8d1/docs/phase-3c.md) | Match-to-match variation as the margin, a deduction for slumps |
| 3 | [`ef7c9ef`](https://github.com/antranig8/club-metrics/blob/ef7c9ef/docs/phase-3c.md) | Judged ability through a model of the group, qualified by standard error, recommended settings |
| 4 | [`d579e43`](https://github.com/antranig8/club-metrics/blob/d579e43/docs/phase-3c.md) | The four gaps found by the re-review. The rest is the current method. |
