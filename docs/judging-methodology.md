# Judging methodology

**2026-12-28 · Policy approved by the owner. No number is approved and nothing scores players.**
The [Constitution](judging-constitution.md) governs. This page is the only authoritative record
of the owner's methodology decisions and of what a scoring implementation must do. The research
behind it is in [Phase 3A](phase-3a.md), missing evidence is collected under
[Phase 3B](phase-3b.md), and [Phase 3C](phase-3c.md) reports the candidate method.

Every statement about judging has one of four standings. A lower one never reads as a higher one.

| Standing | Meaning | Recorded in |
|---|---|---|
| **Approved policy** | The owner decided it. Change it only with the owner's agreement. | The decisions below |
| **Research hypothesis** | Plausible and untested, or tested only on the matches that suggested it | [Phase 3B](phase-3b.md) |
| **Experimental parameter** | A number chosen for synthetic tests. It has no authority over a real award. | [Phase 3C](phase-3c.md#scenario-settings) |
| **Validated finding** | Confirmed on independent evidence through a reviewed PR | [Inventory](data-inventory.md). Nothing is validated for individual credit yet. |

Below, **proposed** fits the approved policy but may still change, and **open** means nobody has
decided.

## Approved decisions

| # | Topic | Approved | Ruled out |
|---|---|---|---|
| 1 | Merit and confidence | Judge performance in the appearances actually played. Report separately how certain the evidence is. An uncertain lead is provisional. | Match volume raising or lowering merit. Handing the award to a better documented player of lower merit. |
| 2 | Individual impact | Overall individual impact comes first. The role played sets expectations, actions establish contribution, club needs give cover its value, and context sets significance. Credit supported creation and defending even when teammates fail to finish or defend. Say so when valuable work goes unmeasured. | EA's rating as an authority. A penalty or bonus for a role change in itself. A stand-in for work that was not measured. |
| 3 | Consistency and peaks | Sustained high quality matters meaningfully. Exceptional performances keep recognition according to their impact and context. Prolonged underperformance can lower merit. | A disproportionate penalty for an occasional poor match or for variation alone. Treating missed matches as poor play. Rewarding stable mediocrity. |
| 4 | Qualification | Decide whether evidence suffices from its quality, playing time and opportunities, independence, role coverage and reliability. Assess each window separately. Too little evidence means unknown. | A mandatory number of appearances or share of matches. Treating thin evidence as poor performance. |
| 5 | Missing or disputed evidence | Evaluate the reliable evidence, disclose every gap, and test whether plausible values could change the outcome for any contender. Proceed if the result holds. Defer if it may not. | Zero for unknown. Picking a favorable source. Automatic exclusion. Merit gained or lost through a recording failure. |
| 6 | Eligible matches | League and playoff matches count, including those that ended early or that a player left early, where participation and credit are reliable. Judge the time actually played. Keep friendlies for research and history. | Friendlies or zero participation in an award. Projection to a full match. An automatic penalty for a disconnect. A minimum playing time, unless validation shows it is needed. |
| 7 | Context | Stakes, opposition strength and difficulty that were reliably known before kickoff influence merit meaningfully, for good and poor performances alike, within one combined limit. They may separate close candidates. | Stakes set from the outcome. A penalty for team defeat. A few decisive matches outweighing sustained excellence disproportionately. |
| 8a | Adaptability | Successful, evidenced cover that met a club need earns a small advantage over otherwise comparable excellence in one role. | Credit per position. Credit twice for one action. A direct penalty for playing one role. |
| 8b | Collective achievement | A player's demonstrated contribution to promotions, titles and comparable success earns modest, bounded recognition. It may separate otherwise comparable candidates. | A bonus for membership, attendance or a trophy. A penalty for team failure. Outweighing clearly superior individual merit. Repeating credit given elsewhere. |
| 9a | Winners | At most one Ballon d'Or winner per window. Other awards may recognize others once their categories and rules are approved. | A shared Ballon d'Or |
| 9b | Close results | Settle close calls with the principles above. Defer if the contenders cannot be reliably distinguished. The owner may open a [manual review](#review-and-override) for evidence that was unavailable or overlooked. | An arbitrary tie-break. A forced winner. Counting any credit again. |
| 10a | Ballon d'Or | One award for the FC 27 annual cycle, targeted for August–September 2027 | |
| 10b | Player of the Month | The first window is 1–31 January 2027, then every calendar month. Evidence, method and release gates still apply. | A promised January winner. Monthly results adding to the Ballon d'Or. |
| 10c | Historical evidence | The annual award uses all available FC 27 competitive evidence that is reliable and attributable, including the December 2026 archive. Cumulative totals are supporting context. | Rebuilding matches from totals. Claiming complete coverage. Matches before January in the January award. |
| 10d | Interim standings | Cumulative annual standings, updated monthly as the Ballon d'Or monthly rankings. The top place is Rank 1 or Leader until the annual award is final. | Calling an interim leader the winner |
| 11 | Work through ANY, the slot that controls AI teammates | Initial award scoring judges the reliably attributable actions of each person's own pro. Additional statistics from controlling other characters are kept apart, for research. | Credit or blame for what a person did through other characters. Reading the exclusion as poor or missing play. |
| 12a | Time zone | Every window uses Eastern Time (`America/New_York`) with its daylight-saving changes. Timestamps stay stored in UTC. | |
| 12b | Which window a match belongs to | The whole match counts where it actually ended, including one that ended early. An uncertain assignment stays unresolved, and its effect is tested under decision 5. | Using the collection time. Splitting a match. Treating EA's timestamp as the end before that is validated. |
| 13 | Setting a match aside | Competitive matches count by default. A genuine technical match may be declared research-only before kickoff, with a recorded reason, for the whole squad. It then counts toward nothing, including confidence, norms and secondary credit. | Exclusion after the fact, for one person, or for a loss, an unusual role or a small squad. The first pilot remains the only exception. |
| 14 | Reliability tiers | Only a **validated** statistic earns merit: measurement, personal attribution and the relevant role and controller conditions are independently confirmed. **Provisional** statistics serve research and sensitivity tests. **Disputed** and **unavailable** ones earn nothing and stay unknown. | Another source standing in. Reading an unavailable contribution as poor play or as forfeiture. |
| 15 | Contenders | **Qualified**, **provisional** or **insufficient evidence**, for each window, from time, opportunities, independence, completeness, attribution, role coverage and reliability. A thin record cannot win on extreme performances. Everyone unresolved stays in the tests of decision 5. | Merit for qualifying. A minimum number of matches or share of attendance. |
| 16 | Role benchmarks | A hybrid of relevant club evidence and validated comparable players, with its uncertainty carried forward and a credible path for every position | Invented benchmarks. Cross-role rankings while a material role is unsupported. New data access without its own approval. |
| 17 | Opportunity on ANY | No automatic bonus, penalty or compensation. Investigate whether own-pro opportunity is lost, and test any material effect under decision 5. | Inferring lost time from the number of open slots. Changing exposure without validation and approval. |
| 18a | What is measured | Contribution domains that combine universal impact with role expectations: finishing, chance creation, distribution and progression, possession, defending, goalkeeping and observable off-ball work. Good and poor actions both count, in context. | Domains reserved for a position. Credit in two domains for one action. Reading unobserved work as poor. |
| 18b | EA rating and man of the match | Descriptive and diagnostic only | Merit points, bonuses, a stand-in for unmeasured work, or grounds to pick a winner |
| 19 | Consistency in practice | Recognize sustained quality, keep exceptional impact, and let prolonged actual underperformance lower merit | Rewarding low variation. Favoring recent play. Later improvement erasing earlier poor play. A fixed bonus, cap or recency weight before calibration. |
| 20 | Context in practice | Assess verifiable pre-match significance, opposition strength, division and tactical circumstances together, within one limit. Automate only what is valid. Context may be missing. | Counting tactical responsibility both as role and as context. Context invented or assigned afterwards. |
| 21 | Secondary influence | Context, cover and collective achievement can separate close performances. Each one and all together stay bounded. | Stacked credit outweighing clearly superior individual merit |
| 22 | Missing evidence | Test plausible values against the leader and for every material rival, jointly. Defer when they change the winner. | Averages filled in as if observed. A stable lead treated as sufficient by itself. |
| 23 | Confidence standard | One joint standard, calibrated on false awards and deferrals. The annual award may require more than a month. Prefer the simplest defensible method, and add complexity only for a demonstrated benefit. | Treating a nominal level as observed accuracy. Separate engines. |
| 24 | Outcomes | **Confirmed**, **provisional** or **undetermined**, with the reason kept. See [outcomes](#outcomes). | A single qualified contender winning automatically |
| 25 | Player of the Month | Eastern calendar months from January 2027. At most one winner, who may win again. Released only after review. An unresolved month may be reconsidered with new evidence under the original rules and window. | A guaranteed January award |
| 26 | Governance | Freeze the method before comparing real players. Hide names in the first evaluation. Verify independently. Keep an audit trail. The owner may [override](#review-and-override) the outcome, and the override is recorded as one. | Presenting an override as a confirmed analytical result. An override changing evidence or scores. Exposing private evidence. |

**One match is set aside.** On 27 December 2026 the owner limited the [first pilot
match](phase-3b.md#pilot-result) to technical validation. It counts toward no individual award and
stays in the history. The [evidence policy](../backend/app/judging/policy.py) identifies this match
alone by a digest of edition, platform and EA match ID. Every participant is excluded even after a
correction or policy file change. Validation and readiness retain it for research. Future award
inputs must use this gate, including for confidence, norms and secondary credit. Decision 13 governs
any later exception. Implementing it needs a declaration saved before kickoff and a reliable link to
the match.

## Award windows

Both awards use the same engine and the same rules version.

| | Ballon d'Or | Player of the Month |
|---|---|---|
| Evidence window | Annual cycle. Start and cutoff open. | Calendar month, Eastern Time |
| Winners | At most one | At most one |
| Sufficient evidence | Assessed for the annual window | Assessed for the month. A monthly trial cannot validate the annual standard. |
| Basis | Recalculated from appearances | Recalculated from appearances |

January 2027 runs from `2027-01-01T05:00Z` to `2027-02-01T05:00Z`, end excluded. The stored time is
EA's own and is not verified as the end of the match. In the pilot it fell
[about 14 minutes after kickoff](phase-3b.md#6-decisive-matches). A match near a boundary therefore
needs its end confirmed.

**History is incomplete.** Collection began in December 2026 and EA serves only about ten recent
matches per category. State the covered window and test what the gap could change. Never describe
the annual award as covering every match.

**Someone must vouch for the match list.** A match that vanished without a trace cannot be tested,
and in [simulations](phase-3c.md#missing-and-lost-evidence) it decides awards. Unless every match of
a window is present or listed as lost, the outcome is undetermined. The declaration is saved with the
result.

**Rules will follow some of the evidence.** December has already been inspected, and January
opens before a method exists. *Proposed:* freeze the rules before anyone compares contenders on
real data, record what had been seen by then, and disclose it with the result.

## Evaluation procedure

The middle column is binding. The right column says what the [candidate method](phase-3c.md) does,
as a proposal, or what is still missing.

| Step | Required | Candidate, or open |
|---|---|---|
| 1. Fix the inputs | One club, window, rules version and input fingerprint | Annual dates open |
| 2. Admit appearances | Decisions 6, 10, 12 and 13. The [evidence policy](../backend/app/judging/policy.toml) holds categories and dates. Report what was left out and why. | End of match unverified |
| 3. Give each field one state | Measured, true zero, missing, invalid, disputed or not applicable. States never merge. The tier of the statistic (decision 14) is separate from the state of a reading. | Criteria for each tier open |
| 4. Credit each action once | Own-pro actions only, under decision 11. One place across statistics, roles, context, cover and achievements. [Families](data-inventory.md#counting-statistics) mark known overlap. | One statistic per family and role. Clean sheets and results earn nothing, because they describe the team. |
| 5. Interpret the role | Impact relative to the role actually played, alongside universal contribution. An unknown role stays unknown. | Every recorded domain counts in every outfield role, more for the core of the role. One reference per role, blending outside players with club members who are not being compared. |
| 6. Form one result per match | Judge actual playing time. No projection. | Time-weighted average of role-relative rates, one cap per match. Aggregation of partial matches still needs evidence. |
| 7. Apply context | Symmetric, recorded before kickoff, inside one combined limit | A weight on the match, bounded over the window. Definitions open. Unknown stakes count as ordinary and are tested in step 11. |
| 8. Summarize the window | Replaying evidence changes neither merit nor confidence. Sustained quality counts, empty periods do not. | The average over the time played. The course of the window is shown beside it and changes nothing. Whether that satisfies decisions 3 and 19 is [open](#owner-decisions-still-open). |
| 9. Add cover and achievement | Small, bounded, tied to what the player did, without repeating credit from steps 4–8 | Average quality of numbered actions, not the number of occasions. An action a statistic already counts earns nothing more. One shared limit with context. |
| 10. Assess the evidence | Separate from merit, per field, role and session | A person's own independent playing time and the readable part of their role. Nothing is borrowed from teammates. |
| 11. Stress the result | Plausible values for every gap, for the leader and all rivals together. Neither EA source is assumed correct. | A wholly lost match could have been anything up to the cap, and still counts in the role it was played in. Plausible ranges for single statistics need validation. |
| 12. Resolve | The [outcomes](#outcomes) below, all rivals at once, independent of names or order | Highest merit first, then evidence, then the margin for errors in the record and the role references |
| 13. Record | Contributions, evidence, gaps, exclusions, context, alternatives, versions and fingerprints. The file saved before kickoff shows when stakes were recorded. | |

**Alternatives are tests, not votes.** Freeze a short list of defensible rule variations first.
They can cast doubt on a leader and never hand anyone the award. Context is approved policy, so
report the result without it as information. A leader need not also win with context switched
off, because context could then block an award but never settle a close one.

### Outcomes

Decision 24 approves three outcomes. Report the first that applies, always with its reason.

| Outcome | When | Consequence |
|---|---|---|
| Undetermined | Fewer than two qualified contenders, an exact tie, a match list that may have holes, a role without an independent reference, or a gap, unmeasured work or an alternative that could change the leader | Defer |
| Provisional | The same leader throughout, but the leader's own evidence is too thin or the lead is within the margin for error. The award does not pass to the next person. | Defer. Show the leader as provisional. |
| Confirmed | The person with the highest merit is qualified, and the lead over everyone exceeds the margin for error with every gap against them | May be awarded after release |

### Review and override

Two different things, never mixed (decisions 9b, 24 and 26):

| | Evidence review | Owner override |
|---|---|---|
| What it does | Adds evidence that was unavailable or overlooked, then applies the same frozen rules | Selects another official outcome, or withholds the award |
| Result | A new analytical outcome beside the original | The official outcome, labelled as an override. Every analytical outcome stays as it was. |
| Record | Source, time, contributor and reason. The same search for every contender. | Time, reason if given, and whether the owner is a contender |

*Proposed review procedure:* 1. Record the original outcome, the reason and the evidence sought.
2. Look for the same kind of evidence for every contender. 3. Save each item with its source, time
and contributor, and never overwrite the original. 4. Rerun the frozen rules and keep both
results. 5. Defer if the outcome is still unresolved.

## Owner decisions still open

| Decision | Why it matters | Proposed |
|---|---|---|
| **Can a thin record block an award?** | Decision 1 forbids passing over someone with higher merit, and decision 15 forbids a thin record from winning. Together they defer whenever a guest shines. In [simulations](phase-3c.md#thin-records) one single-match guest halves the confirmed months, and three leave almost none. | Keep the strict reading. Ignoring guests would pass over someone who played better in 16–37% of the awards. If it proves impractical, name the contenders before a window opens. |
| **How much evidence is enough** | Decision 4 rules out a mandatory number of appearances. Any limit still implies some least amount of play, and without one a short strong run pays. | Measure it in [independent playing time](phase-3c.md#enough-evidence) and readable role coverage, with the size open |
| **Accepted rate of false separations** | How often two people who did the same may be told apart by errors alone. It sets how often an award is given. | Decide after the [recording errors](phase-3c.md#evidence-still-needed) are measured. The year may be stricter than a month. |
| **Sustained excellence** | The average already lowers merit for a slump in proportion, for good. It does not separate steady play from equal highs and lows. | Accept the average with the [course shown](#evaluation-procedure), or state how much more a slump should cost. [Version 3's extra cost](phase-3c.md#consistency) is withdrawn. |
| **Weights and limits** | Together they decide who leads | None proposed. The [scenario settings](phase-3c.md#scenario-settings) are test inputs. Approve one set, frozen before any real comparison, once the evidence below exists. |
| **Unmeasured work** | Off-ball work and much of the build-up are measured by nobody | Name it with every result and test how far it might move merit. [Leaving it out](phase-3c.md#unmeasured-and-unvalidated-work) because awards become rarer is not a reason. |
| **Promotion of a statistic** | Tolerance and sample needed for the validated tier | One tolerable failure rate per statistic, from the [table](phase-3b.md#rules-for-every-test) |
| **Annual dates** | Best fixed before results are known | Start at the first reliable match. Announce the cutoff ahead. |
| **Definitions** | What is decisive, how strong an opponent is, which successes are comparable, and what proves a contribution | Record stakes before kickoff. Describe a contribution by actions, not presence. |
| **Governance details** | Consent, retention, appeals, corrections after release and how long a month can be reconsidered | Release as a separate owner decision |
| **Permissions** | Other clubs, continuous or hosted collection, and the [private application](private-app.md) each need their own approval | Intended club only. Manual collection, and a [trial of scheduled collection](deployment.md#the-trial) approved on 2026-12-27. The application may be [public](deployment.md#who-can-open-it), approved the same day. Neither approves scoring. |

## Questions for evidence

The owner cannot settle these by choice. Each needs data or simulation.

| Question | Where | Blocks |
|---|---|---|
| Which recorded actions are the own pro's, made by that person? Decision 11 needs this and does not answer it. No EA field is confirmed to separate them, or to exclude play by the AI after an exit. Until one is, disputed counts stay disputed under decision 5. | [3B.2](phase-3b.md#2-personal-attribution) | Every individual result |
| Which fields measure defending and goalkeeping? | [3B.3](phase-3b.md#3-defending-and-goalkeeping) | Those roles, and cross-role awards |
| How does time controlling other characters affect own-pro opportunities? [Simulated opportunity loss](phase-3c.md#any-and-lost-opportunity) can hide the best player. The effect and any adjustment need validation. | [3B.2](phase-3b.md#2-personal-attribution) | Fair comparison for whoever is on ANY |
| Is EA's role the role played? Can cover be evidenced? | [3B.4](phase-3b.md#4-roles-played) | Steps 5 and 9 |
| What is normal for each role, from people who are not being compared? | [3B.5](phase-3b.md#5-role-norms) | Cross-role comparison |
| Can stakes, opponents and contributions to success be recorded reliably? | [3B.6](phase-3b.md#6-decisive-matches) | Steps 7 and 9 |
| Who loses evidence, and does short playing time distort results? | [3B.7](phase-3b.md#7-lost-evidence-and-continuity) | Steps 10 and 11, any minimum time |
| Which statistics count the same action? | [3B.8](phase-3b.md#8-overlapping-credit) | Step 4 |
| Does possession lost, or build-up credited to others, distort attacking and midfield roles? The owner's observation is a hypothesis about work in general, not a finding about anyone. | [3B.3](phase-3b.md#possession) | The possession domain |
| How far does EA's record differ from what a person really did, per match and session? | [3B.2](phase-3b.md#2-personal-attribution), then 3C | Step 12. Without it no margin can be stated. |

## Prerequisites for scoring

| Gate | Needs | Status |
|---|---|---|
| **3B · Evidence** | Attribution, role coverage, stakes and continuity shown for the fields used, each through a reviewed PR | [First pilot](phase-3b.md#pilot-result) done. The [stored matches](phase-3b.md#archive-first) come next. Attribution remains open. |
| **3C · Synthetic method** | The procedure as pure functions under `backend/app/judging/`, with a versioned rules file | Synthetic foundation closed. The [candidate method](phase-3c.md) passed its final [independent review](phase-3c.md#what-the-review-changed) and is merged. Some [requirements](phase-3c.md#requirements) are not met. The rules file waits for approved numbers. |
| **Owner decisions** | The open decisions above, informed by 3C | Open |
| **3D · Blind trial** | Reviewed evidence, frozen rules, a finished window nobody has evaluated, hidden names | Blocked by the gates above |
| **3E · Release** | Independent review and a separate decision by the owner | Blocked |

Until 3D, the only result on real data is "undetermined". Synthetic 3C experiments can run
alongside 3B using artificial fixtures only, without a database, collector or real-match adapter.
Every undecided number is a required parameter without a default. Filling in those parameters
does not authorize a real-data trial.

### What 3C must show

Run the whole procedure together on synthetic data. The first four need an agreed tolerance.
[Phase 3C](phase-3c.md#requirements) reports how the candidate does.

- **Fair awards.** Equal players receive awards and deferrals equally in every role and at every
  attendance and coverage. Leading fairly is not enough.
- **No gain from stopping early.** [A fixed minimum](phase-3a.md#what-the-scenarios-showed) was the
  main defence in simulations, and decision 4 rules it out. The evidence standard must replace it.
- **No gain from losing records.** Cover several players at once, whole matches, a fully lost field
  and yes-or-no statistics.
- **No attendance bonus through cover or achievements.** More occasions alone must not raise merit.
- Replaying an appearance, capture or import changes neither merit nor confidence. A correction
  replaces the effective observation and preserves its history. Multiple views of one action
  may resolve a dispute but cannot multiply its sample size. New independent appearances of
  equivalent quality may improve confidence. Volume alone cannot affect merit or promote a
  lower-merit player.
- Actions through other characters, good or bad, change neither merit nor confidence, however many
  slots are open. Switch controllers mid-match, include autonomous actions, and let a character
  continue after a departure. Test whether being on ANY changes a person's own opportunities enough
  to distort comparison.
- The agreed treatment of a long slump shows against steady play with the same average. An empty
  period changes nothing.
- Good and poor decisive performances move merit symmetrically. Every approved limit holds when
  context, cover and achievement meet in one match.
- Renaming or reordering players, adding an overlapping count or relabelling a match afterwards
  changes nothing.
- Unknown replaced by zero is detected. Disputed values never appear as credit.
- Role switches, early exits, safe passing, shot padding, correlated skills, changing line-ups,
  shared sessions, norm errors and values inside every approved range are covered.
