# Judging methodology

**2026-12-27 · Policy approved by the owner. No number is approved and nothing scores players.**
The [Constitution](judging-constitution.md) governs. This page is the only authoritative record
of the owner's methodology decisions and of what a scoring implementation must do. The research
behind it is in [Phase 3A](phase-3a.md), and missing evidence is collected under
[Phase 3B](phase-3b.md).

**Approved** means the owner decided it. Change it only with the owner's agreement. **Proposed**
fits the approved policy but may still change. **Open** means nobody has decided.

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
| 9b | Close results | Settle close calls with the principles above. Defer if the contenders cannot be reliably distinguished. The owner may open a [manual review](#manual-review) for evidence that was unavailable or overlooked. | An arbitrary tie-break. A forced winner. Counting any credit again. |
| 10a | Ballon d'Or | One award for the FC 27 annual cycle, targeted for August–September 2027 | |
| 10b | Player of the Month | The first window is 1–31 January 2027, then every calendar month. Evidence, method and release gates still apply. | A promised January winner. Monthly results adding to the Ballon d'Or. |
| 10c | Historical evidence | The annual award uses all available FC 27 competitive evidence that is reliable and attributable, including the December 2026 archive. Cumulative totals are supporting context. | Rebuilding matches from totals. Claiming complete coverage. Matches before January in the January award. |
| 10d | Interim standings | Cumulative annual standings, updated monthly as the Ballon d'Or monthly rankings. The top place is Rank 1 or Leader until the annual award is final. | Calling an interim leader the winner |
| 11 | Work through ANY, the slot that controls AI teammates | Initial award scoring judges the reliably attributable actions of each person's own pro. Additional statistics from controlling other characters are kept apart, for research. | Credit or blame for what a person did through other characters. Reading the exclusion as poor or missing play. |

**One match is set aside.** On 27 December 2026 the owner limited the
[first pilot match](phase-3b.md#pilot-result) to technical validation. It counts toward no individual
award and stays in the history. The [evidence policy](../backend/app/judging/policy.py) identifies
this match alone by a digest of edition, platform and EA match ID. Every participant is excluded
even after a correction or policy file change. Validation and readiness retain it for research.
Future award inputs must use this gate, including for confidence, norms and secondary credit.
A general exception rule remains [open](#owner-decisions-still-open).

## Award windows

Both awards use the same engine and the same rules version.

| | Ballon d'Or | Player of the Month |
|---|---|---|
| Evidence window | Annual cycle. Start and cutoff open. | Calendar month. Time zone open. |
| Winners | At most one | Open |
| Sufficient evidence | Assessed for the annual window | Assessed for the month. A monthly trial cannot validate the annual standard. |
| Basis | Recalculated from appearances | Recalculated from appearances |

**History is incomplete.** Collection began in December 2026 and EA serves only about ten recent
matches per category. State the covered window and test what the gap could change. Never describe
the annual award as covering every match.

**Rules will follow some of the evidence.** December has already been inspected, and January
opens before a method exists. *Proposed:* freeze the rules before anyone compares contenders on
real data, record what had been seen by then, and disclose it with the result.

## Evaluation procedure

The middle column is binding. The right column names what still needs a decision or evidence.

| Step | Required | Proposed or open |
|---|---|---|
| 1. Fix the inputs | One club, window, rules version and input fingerprint | Contender rule open |
| 2. Admit appearances | Decisions 6 and 10. The [evidence policy](../backend/app/judging/policy.toml) holds categories and dates. Report what was left out and why. | Window dates open |
| 3. Give each field one state | Measured, true zero, missing, invalid, disputed or not applicable. States never merge. | |
| 4. Credit each action once | Own-pro actions only, under decision 11. One place across statistics, roles, context, cover and achievements. [Families](data-inventory.md#counting-statistics) mark known overlap. | Proposed: EA's rating, man of the match, clean sheets and results earn no credit. They repeat other actions or describe the team. |
| 5. Interpret the role | Impact relative to the role actually played, alongside universal contribution. An unknown role stays unknown. | Reference group open. If outside norms are used, measure them after any cap and carry their uncertainty forward. |
| 6. Form one result per match | Judge actual playing time. No projection. | How a match with unreadable fields becomes one result is open. Proposed: one cap per match. |
| 7. Apply context | Symmetric, recorded before kickoff, inside one combined limit | Definitions, limit and matches with unknown stakes open |
| 8. Summarize the window | Replaying evidence changes neither merit nor confidence. Sustained quality counts, empty periods do not. | Summary, cap and treatment of a slump open. A cap alone [cannot see a slump](phase-3a.md#what-the-scenarios-showed). |
| 9. Add cover and achievement | Small, bounded, tied to what the player did, without repeating credit from steps 4–8 | Sizes open, and whether they share a limit with context. Proposed: measure quality, not the number of occasions. |
| 10. Assess the evidence | Separate from merit, per field, role and session | Standard open |
| 11. Stress the result | Plausible values for every gap, for the leader and all rivals together. Neither EA source is assumed correct. | Bounds open. The [simulated check](phase-3a.md#exploratory-methods) assumes normal variation and is no worst case. |
| 12. Resolve | The [outcomes](#outcomes) below, all rivals at once, independent of names or order | Confidence standard open. Proposed: redraw sessions and norms together. |
| 13. Record | Contributions, evidence, gaps, exclusions, context, alternatives, versions and fingerprints. The file saved before kickoff shows when stakes were recorded. | |

**Alternatives are tests, not votes.** Freeze a short list of defensible rule variations first.
They can cast doubt on a leader and never hand anyone the award. Context is approved policy, so
report the result without it as information. A leader need not also win with context switched
off, because context could then block an award but never settle a close one.

### Outcomes

Check in this order and report the first that applies. Decisions 5, 9a and 9b require the
deferrals. The five categories and their order are proposed.

| Outcome | Meaning | Consequence |
|---|---|---|
| Not supported | No detectable difference, or missing evidence or an unjudgeable role could change the answer | Defer |
| Exact tie | Equal results | Defer. Never shared, never settled by order. |
| Reversal | Frozen alternatives name different leaders | Defer |
| Separated | One player leads under the approved confidence standard | May be awarded after release |
| Close, stable | The same player leads throughout but is not separated | Provisional lead. Whether it can ever be awarded is [open](#owner-decisions-still-open). |

Player of the Month follows the same outcomes. Whether it may be shared is open.

### Manual review

**Approved.** The owner may add evidence or information that was previously unavailable or
overlooked. The same rules are then applied again. A review corrects the evidence. It does not
choose the winner. Keep the source, an audit trail and equal treatment of all contenders.

*Proposed procedure:* 1. Record the original outcome, the reason and the evidence sought.
2. Look for the same kind of evidence for every contender. 3. Save each item with its source, time
and contributor, and never overwrite the original. 4. Rerun the frozen rules and keep both
results. 5. Defer if the outcome is still unresolved.

*Open:* who confirms the evidence, who decides when the owner is a contender, appeals and
time limits.

## Owner decisions still open

| Decision | Why it matters | Proposed |
|---|---|---|
| **Time zone and annual dates** | Best fixed before 1 January, so nobody chooses knowing the results. Under UTC a late evening match can fall in the next month. | One named zone for all windows, the squad's own. Annual start at the first reliable match. Cutoff announced ahead. |
| **When contenders are reliably distinguished** | In simulations a leader was separated in 0–5% of cases with 8 matches each and 7–32% with 40. A strict standard defers most months. A loose one rewards chance. [Phase 3C](phase-3c.md#how-often-is-anyone-separated) compares three. | Agree the acceptable chance of a wrong winner, then compare award and deferral rates on synthetic data |
| **Who is a contender** | If thin evidence always blocks, a player seen once could hold up every award. If it never does, that is an attendance cutoff. A missing match can affect several rivals. In [simulations](phase-3c.md#who-is-a-contender), three people seen once sharply reduced separation. | Test opportunity and reliability across roles without an appearance threshold. Keep thin evidence unknown. Check whether plausible gaps change the result for anyone under decision 5. |
| **A single contender** | There is nobody to compare with | Defer |
| **Roles that cannot be judged** | Defending and goalkeeping are barely measured. Article 2 requires a credible path for every position. | No cross-role award while the result depends on such a role. Test a single appearance in one with plausible values, as in decision 5. |
| **Size of each influence** | Peaks, slumps, context, cover and achievement pull against each other. One promotion match can qualify for several. | Choose them together after synthetic tests, before seeing real results |
| **Definitions** | What is decisive, how strong an opponent is, which successes are comparable, and what proves a contribution | Record stakes before kickoff. Describe a contribution by actions, not presence. |
| **Setting a match aside** | The pilot match was excluded after its result was known. As a habit, that could remove poor matches or a rival's best one. | Only when declared before kickoff, for every player in the match, with a recorded reason |
| **Player of the Month rules** | Sharing, release date and how long a deferral stays open | One winner or none |
| **Role of EA's rating** | Decision 2 allows it as supporting evidence | Show it beside a result, without credit |
| **Governance** | Consent, retention, sharing, corrections after release, conflicts of interest and the review questions above. Whoever sets the rules may be a contender. | Independent review of the frozen rules. Release as a separate owner decision. |
| **Permissions** | Other clubs, continuous or hosted collection, and the [private application](private-app.md) each need their own approval | Intended club only. Manual collection, and a [trial of scheduled collection](deployment.md#the-trial) approved on 2026-12-27. The application may be [public](deployment.md#who-can-open-it), approved the same day. Neither approves scoring. |

## Questions for evidence

The owner cannot settle these by choice. Each needs data or simulation.

| Question | Where | Blocks |
|---|---|---|
| Which recorded actions are the own pro's, made by that person? Decision 11 needs this and does not answer it. No EA field is confirmed to separate them, or to exclude play by the AI after an exit. Until one is, disputed counts stay disputed under decision 5. | [3B.2](phase-3b.md#2-personal-attribution) | Every individual result |
| Which fields measure defending and goalkeeping? | [3B.3](phase-3b.md#3-defending-and-goalkeeping) | Those roles, and cross-role awards |
| How does time controlling other characters affect own-pro opportunities? [Simulated opportunity loss](phase-3c.md#time-spent-on-any) can disadvantage the controller. The effect and any adjustment need validation. | [3B.2](phase-3b.md#2-personal-attribution) | Fair comparison for whoever is on ANY |
| Is EA's role the role played? Can cover be evidenced? | [3B.4](phase-3b.md#4-roles-played) | Steps 5 and 9 |
| What is normal for each role? | [3B.5](phase-3b.md#5-role-norms) | Cross-role comparison |
| Can stakes, opponents and contributions to success be recorded reliably? | [3B.6](phase-3b.md#6-decisive-matches) | Steps 7 and 9 |
| Who loses evidence, and does short playing time distort results? | [3B.7](phase-3b.md#7-lost-evidence-and-continuity) | Steps 10 and 11, any minimum time |
| Which statistics count the same action? | [3B.8](phase-3b.md#8-overlapping-credit) | Step 4 |
| How much evidence is enough? | 3B.1, then 3C | Step 10 |

## Prerequisites for scoring

| Gate | Needs | Status |
|---|---|---|
| **3B · Evidence** | Attribution, role coverage, stakes and continuity shown for the fields used, each through a reviewed PR | [First pilot](phase-3b.md#pilot-result) done. Attribution remains open. |
| **3C · Synthetic method** | The procedure as pure functions under `backend/app/judging/`, with a versioned rules file | [First experiment](phase-3c.md) reviewed. Settings are fingerprinted in memory. The rules file, validation and tolerances remain open. |
| **Owner decisions** | The open decisions above, informed by 3C | Open |
| **3D · Blind trial** | Reviewed evidence, frozen rules, a finished window nobody has evaluated, hidden names | Blocked by the gates above |
| **3E · Release** | Independent review and a separate decision by the owner | Blocked |

Until 3D, the only result on real data is "not supported". Synthetic 3C experiments can run
alongside 3B using artificial fixtures only, without a database, collector or real-match adapter.
Every undecided number is a required parameter without a default. Filling in those parameters
does not authorize a real-data trial.

### What 3C must show

Run the whole procedure together on synthetic data. The first four need an agreed tolerance.
[Phase 3C](phase-3c.md#what-3c-had-to-show) reports how the first version does.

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
