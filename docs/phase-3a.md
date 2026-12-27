# Phase 3A: judging methodology proposal

**2026-12-27 · Research draft with two owner-approved principles.**
The [Constitution](judging-constitution.md) governs. No scoring method, weights, thresholds or
awards are approved. [Phase 2B](phase-2b.md#attribution) still blocks individual evaluation.
[Phase 3B](phase-3b.md#first-batch) begins with one ordinary competitive match.

## Owner decisions

1. **Separate performance merit from evidence confidence.** Judge performance in actual
   appearances. Match volume must never directly raise or lower merit. More evidence can
   change confidence in a conclusion. The minimum evidence and deferral rules remain open.
2. **Overall individual impact takes precedence within a position-aware framework.** Consider
   universal contributions and the demands of the role actually played. Recognize demonstrated
   contributions to club needs, including successful positional coverage. A role change alone
   establishes no credit. EA ratings have no authority over the judgment.

## Exploratory comparison

A plain average can favor short records when choosing the highest value because short records
vary more by chance. The simulations also test a confidence-adjusted **balanced score**:

> (player's average − evidence-weighted candidate average) ÷ √(estimated between-player variance
> + expected noise variance of the player's average)

With identical averages of 0.60 over 10 and 40 matches, and eight others averaging zero over
20, the scores are 1.29 and 2.04. For below-average play the effect reverses. This direct effect
of volume rules the balanced score out as a judging method. It remains a research comparison
only and cannot determine merit, break a tie or veto an outcome.

## Method

The steps below are proposals subject to the [owner decisions](#owner-decisions). The choice
of estimator, evidence tests and outcome rules remains open.

| Step | Rule | Protects against |
|---|---|---|
| 1. Admit | Apply the [evidence policy](phase-2.md#decisions-for-approval) once approved. Each field is measured, a true zero, missing, invalid, disputed or not applicable. These states never merge. | Treating unknown as zero. A keeper who faced no shots differs from one whose shots are unknown. |
| 2. Credit once | One action earns credit in one place only, across statistics, universal and role parts, and secondary evidence. EA rating, man of the match, clean sheets and results stay out. | Double counting |
| 3. Compare with the role | Interpret individual impact using the role played and the club need met. Test outside role norms as context. | Attacking bias, penalties for covering a role |
| 4. Combine and cap | Combine the parts into one result per match and cap it once. Measure the norm **after** the cap. | One freak match. Recheck the role baseline after capping, especially for rare actions. |
| 5. Weigh the evidence | Count matches' worth of evidence for each field, reduced for lost records, unequal weights and matches in the same session. | Presenting eight readable matches as twenty |
| 6. Assess merit | Evaluate demonstrated impact across actual appearances. Report evidence confidence separately. | Direct effects of attendance on merit |
| 7. Test | Resample sessions and norms together, comparing the leader with all rivals at once. Separately apply a fixed list of alternative rules, and the lost-record check, to every contender. | Confusing luck, unreliable norms and policy choices |
| 8. Decide and explain | Report one outcome from the table below, with contributions, evidence counts, exclusions and fingerprints. | False certainty |

**Lost-record check.** Readable records are averaged as they are, with their smaller evidence
count. Then suppose the leader lost their weakest records and everyone else lost their strongest,
all at once. If the leader changes, the result is not supported. Neither EA source is assumed
correct, and nobody is accused of anything. This is a **sensitivity check, not a worst-case
bound**. It assumes normal variation. If a yes-or-no statistic is "no" in 40% of matches
and exactly those are lost, its average moves by 0.82 where the check allows 0.64.

**What confidence means.** The report may say how often the same player would lead if sessions
and norms were redrawn. The simulations below calculate something else, the chance of having the
highest underlying level under independent normal noise. They do not validate the reported figure.

**Fixed alternatives.** Every corner of the approved weight ranges, both cap limits, context on
and off, each source of disputed fields for sensitivity only, and comparison with teammates in the
same matches. The list is frozen before the window opens and contains no random draws. An
alternative can cast doubt on a leader. It cannot hand anyone a share of the award. Corners are
enough only while results change in proportion to the weights. With nonlinear steps such as
capping, test values inside the ranges too.

Outcomes are checked in this order. The first that applies is reported.

| Outcome | Meaning |
|---|---|
| Not supported | Fewer than two candidates, no detectable difference, or lost evidence or an unjudgeable role that could change the answer |
| Exact tie | Equal results, never broken by the order of names or records |
| Reversal | Approved alternatives name different leaders |
| Separated | One player leads with the approved joint confidence |
| Close, stable | The same player leads throughout, but others are statistically comparable |

What each outcome awards is an [owner decision](#decisions-for-approval).

**Unsupported roles.** One disputed appearance in a role nobody can judge yet should neither
cancel an award nor disappear. Test whether any plausible value for it changes the outcome. If
not, disclose it and continue. If so, the approved deferral rule applies.

**Consistency** remains open. Test sustained quality across periods with actual appearances.
Avoid penalizing variation or empty periods. A capped average alone can hide a slump.
Thirty results of 0.50 tie with fifteen of −0.25 followed by fifteen of 1.25 at every cap tested.

**Decisive matches** would count more only with reliable pre-kickoff evidence. The proposed
adjustment applies symmetrically. **Collective achievements** require a record of the player's
contribution over the relevant matches, the opportunities available and the quality of evidence.
**Adaptability** requires evidence of what the club needed and how effectively the player
covered it. How these contributions influence close results remains open. Avoid crediting
the same action twice. **Opposition strength** needs reliable pre-match evidence.

| | Player of the Month | Ballon d'Or |
|---|---|---|
| Window | Calendar month, UTC | Fixed season dates, UTC, announced in advance |
| Method, norms, alternatives | Same version | Same version |
| Minimum evidence | Set separately | Set separately. A monthly trial cannot validate it. |
| Typical outcome | Close or not supported | Separated more often, not guaranteed |
| Relation | None | Recalculated from appearances. Monthly awards never feed into it. |

## Status after review

| Concern | What was done | Status |
|---|---|---|
| Personal attribution and coverage | [Phase 3B](phase-3b.md) plans controlled sessions and separate holdouts. No new evidence exists yet. | **Open.** Blocks awards. |
| Roles and outside norms | Corrected the workload, the label control and the effect of wrong spreads. There is no validated comparison between roles. | **Open.** Blocks cross-role awards. |
| Attendance neutrality | The exploratory balanced score changes merit with volume. Plain averages and some decision checks favor short records. Test the full decision process under the approved separation principle. | **Partial** |
| Selective loss of records | Separate states, visible evidence counts, and one check covering leader and challengers together. It assumes normal variation. Whole missing matches and a completely lost field are untested. | **Partial** |
| Cap and context | One cap and one credit path. The size of the cap changes the effect of decisive matches. How to recognize contributions to achievements and successful cover remains untested. | **Partial** |
| Outcome definitions | Outcomes have a fixed order, never depend on the order of candidates, and cover ties, single candidates and no detectable difference. Not tested with session, norm and role errors together. | **Partial** |
| Reliability report | Independently recounted with identical results. Rating checks, fingerprints, row counts and ranges were then corrected. | Reproduced. Exploratory only. |

## What the scenarios showed

[The script](../scripts/methodology_scenarios.py) uses synthetic players only. Run it with
`uv run --frozen python scripts/methodology_scenarios.py`. Unless stated, there are ten
candidates. They either do not differ at all, or differ so that one appearance has a
reliability of 0.2, meaning a fifth of its variation reflects the player.

The script compares earlier drafts. Its “revised” and “decisions” scenarios use the
exploratory balanced score. Neither simulates a final application of the owner decisions.

**One unusual candidate among ten.** A fair result is 10%. This covers the score, evidence
counts and the leader's side of the lost-record check. It leaves out the cap, norm errors and
challengers.

| One candidate, all players equal | Plain average | Balanced lead | Balanced lead survives the check | Same three when players differ |
|---|---|---|---|---|
| Plays 10 matches, others 30 | 21% | 11% | 11% | 12 / 10 / 10% |
| Stops after a strong run of 10 or more | 17% | 15% | 15% | 13 / 11 / 11% |
| Loses the 12 weakest of 30 passing records | 66% | 62% | 8% | 25 / 25 / 10% |
| Loses 12 of 30 passing records at random | 12% | 10% | **0%** | 11 / 10 / **3%** |
| Has six decisive matches at weight 3 | 13% | 10% | 10% | 11 / 10 / 10% |
| Pads one count by one normal spread | 93% | 93% | **93%** | 38 / 38 / **38%** |

The figures in bold are real weaknesses. The check cannot tell honest losses from convenient
ones, so honest players pay for it. No calculation detects padding. Only statistics that resist
it do, so rates and volumes must be checked together before either is approved.

**Whole decisions, simplified.** The plain average stands in for all fixed alternatives. The cap,
norms and sessions are left out. The last column shows who holds the separated or close results
that remain.

| Case | Fair share | Share of balanced leads | Not supported | Reversal | Separated | Share of remaining results |
|---|---|---|---|---|---|---|
| Equal players, half with 10 matches, half with 40 | 50% | 52% | 56% | 9% | 0% | **72%** short records |
| Same, short records 25% noisier than assumed | 50% | 64% | 35% | 10% | 0% | **82%** |
| Same, short records 20% less noisy than assumed | 50% | 40% | 73% | 7% | 0% | 51% |
| Players differ, same split | 50% | 50% | 0% | 7% | 16% | 54% |
| Equal players, one lost 12 of 30 records in one field | 10% | 9% | 79% | 0% | 0% | **0%** affected player |
| Players differ, same loss | 10% | 10% | 22% | 0% | 26% | **4%** |

A score can be fair on its own and the decision built on it unfair. Requiring agreement with the
plain average hands the remaining results to short records when players are equal. Any final rule
must be judged on who receives awards and who is deferred, not on who leads.

| Question | Result | Consequence |
|---|---|---|
| Is attendance neutral? | Half the field played 10 matches and half 40. The short half won 78% on plain averages if players were equal and 55% if they differed. Pooling toward an assumed spread gave 57% and 39%. The balanced score gave 53% and 48%, without choosing worse winners. The shorter record of two equal stars won 42–48%. | Use these comparisons to test bias. Keep confidence separate from merit. |
| Do sessions matter? | If 20–40% of variation is shared within a session, ignoring it gave short records 60–65%. Counting it gave 53%. | Resample sessions, not matches |
| Can stopping early pay? | After a strong run, 16–20% with minimums of 5–10 matches and 11% with 20. | The minimum is the main defence |
| Can easy matches pay? | One of ten equals playing the easier half won 28–63%. Compared with teammates in each match, 10%. | Fixed alternative, or the main result if difficulty proves material. It cannot compare groups who never share a match. |
| Who bears lost evidence? | Where players differ, losing 12 of 20 records at random left 2% keeping a lead instead of 10%. In 23% of trials the affected player might have been a hidden winner. | A contender needs a minimum of readable evidence, both to win and to block |
| Is a disputed source safe? | Taking the higher source gave 30–45% where it was wrong. | Never choose a source |
| Can every role win? | With everything known, the best player won 69–72% whatever their role. On today's fields, 32% for a defender and 19% for a keeper. With one outfield weighting, 56–66%. | Role-specific parts, and no award on today's fields |
| Do wrong assumptions matter? | Role spreads wrong by 20% cost 4–5 points. Ignoring that attack and passing go together moved keepers from 10% to 8% of awards. If keepers truly differ half as much, the best of them won 48%. | Measure spread and overlap |
| How many outside players? | With 30 people seen ten times, forwards' share of awards still moved by ±11 points. Matching that with people seen once needs about 107 per role. | See [limitations](#remaining-limitations) |
| Is the listed role safe? | An average forward listed as a defender won 100% on today's fields, 47% with capped fields, and 0% once defending counted. Listed correctly, 1%. | Check labels. Judge no role before its work is measured. |
| Is covering a role fair? | With an assumed cost for an unfamiliar role, one of two equals won 5% when judged by usual role, 35% by role played and 65% with a bonus. | Role played. The real cost in this club is unknown. |
| What does a cap reward? | Steady play beat equally good but streaky play 53% of the time with a cap at 3 and 62% at 2. Against rare peaks with the same average, 68% and 82%. | The cap is a value judgement, not a technical detail |
| How big can decisive weight be? | Three heroic matches overtook a far better season 11% of the time at weight 1.5, 23% at 2 and 53% at 3. With matches capped at 3 this was 7%, 14% and 39%, and at 2 it was 3%, 6% and 19%. Labelling afterwards, or paying only for good matches, gave 17% at weight 2 instead of 10%. | Symmetric, recorded first. Choose the weight and the cap together. |
| Do achievements double count? | Added to decisive weight, they gave the player who was present 56% against an equal. A bonus for taking part gave 66%. | Test recognition without duplicate credit |
| How often is anyone separated? | With 8 matches each, 0–5%. With 40, 7–32%, and the separated leader was truly best 95–98% of the time. | Expect close results and say so. These rates assume known, independent, normal noise. |
| How wide can weight ranges be? | The leader survived every corner of a ±5% range 88–89% of the time, ±20% 58–59%, and 0.2 to 0.5 only 27%. | Agree narrow ranges, or most awards become reversals |

## Engineering checks

- One credit per action. Six separate evidence states. No choosing between disputed sources.
- If using outside norms, measure them after capping and propagate their uncertainty.
- Track evidence per field and session separately from merit. Define session boundaries before
  the window opens.
- Check all rivals together, freeze alternatives and outcome precedence, and test candidate
  order. Report the influence of context separately.

## Decisions for approval

The [owner decisions](#owner-decisions) constrain the options below. Recommendations are
proposals only. The [Phase 2 decisions](phase-2.md#decisions-for-approval) on dates, categories,
forfeits, playing time and data sharing also stay open.

| # | Decision | Recommendation | Main alternative |
|---|---|---|---|
| 1 | **Merit and confidence.** Separation approved. How should impact be summarized? | Test an average over actual appearances with confidence reported separately | Other volume-neutral summaries |
| 2 | **Position-aware impact.** Priority approved. Which comparisons and reference groups support it? | Test universal and role-specific evidence against demonstrated club needs | Within-role recognition if cross-role evidence is insufficient |
| 3 | **Consistency.** How much one extraordinary match may count, and whether a long slump matters between close candidates. | A mild cap, with results by period shown | No cap, so peaks count in full |
| 4 | **Evidence standards.** Acceptable error, minimum evidence per window and role, treatment of exits. | Choose the acceptable advantage, then derive the minimum | A fixed number of matches |
| 5 | **Cost of lost evidence.** An honest player can lose a lead they earned. | Defer when it could change the winner. Contenders below the readable minimum neither win nor block. | Award the leader and disclose the doubt |
| 6 | **Unsupported roles.** What happens while a role cannot be judged. | Hold cross-role awards. Use the plausible-value test for single appearances. | Recognition within supported roles only |
| 7 | **Context.** What counts as decisive, who records it, what a missing record means, the total limit. | The owner records it before kickoff. Unrecorded matches count normally. One small limit for all context. If the leader must also lead without context, context can block an award but never settle a close one. Decide which is meant. | No context until 3B shows it is recorded reliably. This leaves part of Article 5 unmet. |
| 8 | **Achievements and adaptability.** How should evidence of individual contribution and successful coverage affect close decisions? | Report the contribution without points, once a rule for describing it is agreed | A capped credit in close results, with its overlap with decisive weight defined |
| 9 | **Resolution.** Confidence level, and what each outcome awards. | Separated: award. Close and stable: award, naming the comparable players. Reversal or not supported: defer. Exact tie: share. A single eligible candidate: undecided. | A vote limited to the comparable players |
| 10 | **Outside research.** Whether to collect other clubs for norms. | Decide after the [3B feasibility result](phase-3b.md#5-role-norms) | Accept role-specific recognition only |
| 11 | **Governance.** Consent, sharing, appeals, corrections, version freeze, release. | Freeze before a window opens, after independent review. Keep release separate. Those choosing weights may be candidates, so choose before seeing results. | None proposed |
| 12 | **Private application first.** The [roadmap](../ARCHITECTURE.md#roadmap-and-decision-boundaries) holds the API and dashboard until these decisions are made. A review suggested allowing private match history, coverage and labelled source comparisons sooner, without personal credit or rankings. | None. It would change the roadmap, privacy and sharing. | Keep the current order |

## Implementation plan

1. **Retain** the two approved principles and keep the remaining methodology open.
2. **3B · Evidence.** Follow the [plan](phase-3b.md). Declare each test and its failure rule first.
3. **3C · Method on synthetic data**, after resolving the open parts of decisions 1–9.
   Add pure functions under `backend/app/judging/` and a versioned methodology file. Use no real players until the
   evidence passes review. Until then the only real result is "not supported".
4. **3D · Blind trial.** Freeze first. Use a finished, unseen window with names hidden. Keep a
   private manifest of inputs, corrections, seeds and versions.
5. **3E · First award**, on a future window, after a separate release by the owner.

3C must first define what this draft leaves open:

- How a match with some unreadable fields becomes one capped result
- Who is a candidate, frozen before the window opens
- How sessions, shared matches and norm errors are resampled together
- What an achievement or role-cover statement must contain

It must then show, with every step combined on synthetic data:

- Awards and deferrals are fair to equal players in every role, at every admitted attendance and
  coverage, within the agreed tolerance. Leading fairly is not enough.
- Holding performance and opportunities per appearance constant, repeating the same record
  changes no merit. Test confidence separately, including when noise is misjudged.
- Losing records never improves a player's outcome beyond the agreed tolerance. Cover several
  players at once, whole missing matches, a completely lost field and yes-or-no statistics.
- Adding an overlapping count, relabelling a match afterwards or renaming players changes nothing.
- Unknown replaced by zero is detected. Disputed values never appear as credit.
- Role switches, safe passing, shot padding, correlated skills, changing line-ups, unequal evidence
  and weights inside the approved ranges are covered, along with the cases above.

## Remaining limitations

- **Personal attribution is unverified.** Everything else depends on it.
- **The balanced comparison assumes known noise.** If short records are 25% noisier than assumed, they
  take 64% of leads among equal players. If they are 20% less noisy, 40%. Nothing stored can
  settle this yet.
- **The complete method is untested.** The cap, norms, sessions, lost records and outcomes were
  simulated separately or in part.
- **Norms may be out of reach.** At the stored rate, 107 people seen once would take about 50
  matches for forwards or midfielders, 214 for defenders and 1,070 for keepers. This illustrates
  the workload under assumed reliability. It is not a target, and ten matches make it rough.
- **Reliability is barely known.** The stored rating gives 0.20, or 0.12–0.28 when one person or
  match is left out. That range is not a confidence interval. On reconciled rows it gives
  0.15, and completed passes drop from 0.62 to 0.05. Reconciliation allows small discrepancies.
  A lasting recording error can look like skill. Even with 100 matches each for ten people,
  the middle 90% of simulated estimates for a true 0.20 ranged from 0.08 to 0.32.
- **Equal standardized differences can hide differences in impact.** Role norms can obscure
  differences in the strength of each reference group. Marking often goes unrecorded.
- **The balanced score depends on who is a candidate.** Withdrawing one other candidate changed
  the leader in about 1% of trials. Fix the list by an agreed rule.
- **Opportunity is only partly neutral.** Chances depend on teammates and tactics. Someone who
  missed a promotion for personal reasons must incur no penalty. Test for indirect effects of
  unequal access to decisive matches.
- **The simulations are simple.** Performances are mostly normal and their noise is known. They
  compare methods and expose weaknesses. They calibrate nothing and show no real player's chances.
- **Ten candidates are few.** No method creates separation that the matches do not contain.

Background: [visible uncertainty in league tables](https://www.bristol.ac.uk/media-library/sites/cmm/migrated/documents/statistical-issues-for-league-tables1.pdf),
[estimating values and ranks together](https://rss.onlinelibrary.wiley.com/doi/abs/10.1111/1467-9868.00135),
[joint comparisons of ranks](https://doi.org/10.1093/restud/rdad006),
[sensitivity analysis for missing data](https://www.nationalacademies.org/read/12955/chapter/7).
