# Phase 3A: judging methodology proposal

**2026-12-27 · Draft for later approval. Nothing here is approved, active or implemented.**
The [Constitution](judging-constitution.md) governs. This document contains no weights,
thresholds or rankings. Two independent reviews, of `3b421ec` and `d3431de`, shaped it.
[Status after review](#status-after-review) shows what they left open, which is most of it.
Awards stay blocked by the [Phase 2B limits](phase-2b.md#attribution). [Phase 3B](phase-3b.md)
plans the evidence work.

**In short.** Compare each appearance with what is normal for the role played. Average over the
matches played. Judge how unusual that average is for a record of its length. Test whether lost
evidence or a reasonable change of rules would name someone else. Say plainly when the matches
cannot separate the candidates. Both awards use the same method on different windows.

## What an award recognizes

*How well did this player perform, for the role they were playing, in the matches they played
in this window?* It should not reward attendance itself, and it does not claim who is the better
player.

Plain averages have a known fault. A short record swings further by luck, in both directions, so
the highest average too often belongs to someone who played little. This draft therefore orders
candidates by a **balanced score**:

> (player's average − candidates' average) ÷ √(real variation between candidates + variation
> expected by luck in a record of that length)

The candidates' average counts longer records more. The real variation is estimated from the
candidates themselves.

**The balanced score has its own fault.** It measures how unusual a record is, not only how good
it was. If two players both average 0.60 over 10 and 40 matches, and eight others average zero
over 20, they score 1.29 and 2.04. The longer record leads although the play was equal. For
below-average play the effect reverses. The main alternative keeps the plain average as the
result and uses uncertainty only to defer. It favors short records. Which fault is more
acceptable is a judging decision, not a statistical one, and it is
[open](#decisions-for-approval).

## Method

| Step | Rule | Protects against |
|---|---|---|
| 1. Admit | Apply the approved [evidence policy](phase-2.md#decisions-for-approval). Each field is measured, a true zero, missing, invalid, disputed or not applicable. These states never merge. | Treating unknown as zero. A keeper who faced no shots differs from one whose shots are unknown. |
| 2. Credit once | One action earns credit in one place only, across statistics, universal and role parts, and secondary evidence. EA rating, man of the match, clean sheets and results stay out. | Double counting |
| 3. Compare with the role | Use the role played in that match. Subtract the outside norm and divide by its normal spread. | Attacking bias, penalties for covering a role |
| 4. Combine and cap | Combine the parts into one result per match and cap it once. Measure the norm **after** the cap. | One freak match. Capping against an uncapped norm costs an exactly ordinary player 0.1 of a spread on rare actions. |
| 5. Weigh the evidence | Count matches' worth of evidence for each field, reduced for lost records, unequal weights and matches in the same session. | Presenting eight readable matches as twenty |
| 6. Score | Average the readable records. Compute the balanced score and show the plain average beside it. | Luck in short records |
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
and off, each source of disputed fields, plain averages, and comparison with teammates in the
same matches. The list is frozen before the window opens and contains no random draws. An
alternative can cast doubt on a leader. It cannot hand anyone a share of the award. Corners are
enough only while results change in proportion to the weights. The cap and the estimated variation
break that, so values inside the ranges need testing too.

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

**Consistency** is represented only by the average. Results for each part of the window are shown
with the matches behind them. Variation and empty periods are never deducted. This is incomplete.
Thirty results of 0.50 tie with fifteen of −0.25 followed by fifteen of 1.25 at every cap tested.

**Decisive matches** count more whether they went well or badly, and only if the stakes were
recorded before kickoff. **Achievements and adaptability** are reported beside the result without
points, because the matches behind them are already in the average. A trophy label is not enough.
Each achievement must state what the player contributed over the matches that earned it, the
quality of that evidence and the matches available to them. No testable rule for this exists yet.
**Opposition strength** is not used until a rating from before the match exists.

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
| Attendance neutrality | The balanced score removes most short-record bias when its assumptions hold. Equal play still scores higher on a longer record, wrong noise assumptions bring bias back, and the remaining checks favor short records again. | **Partial** |
| Selective loss of records | Separate states, visible evidence counts, and one check covering leader and challengers together. It assumes normal variation. Whole missing matches and a completely lost field are untested. | **Partial** |
| Cap and context | One cap and one credit path. The size of the cap changes the effect of decisive matches. Recognition of achievements and adaptability has no testable rule. | **Partial** |
| Outcome definitions | Outcomes have a fixed order, never depend on the order of candidates, and cover ties, single candidates and no detectable difference. Not tested with session, norm and role errors together. | **Partial** |
| Reliability report | Independently recounted with identical results. Rating checks, fingerprints, row counts and ranges were then corrected. | Reproduced. Exploratory only. |

## What the scenarios showed

[The script](../scripts/methodology_scenarios.py) uses synthetic players only. Run it with
`uv run --frozen python scripts/methodology_scenarios.py`. Unless stated, there are ten
candidates. They either do not differ at all, or differ so that one appearance has a
reliability of 0.2, meaning a fifth of its variation reflects the player.

**One unusual candidate among ten.** A fair result is 10%. This covers the score, evidence
counts and the leader's side of the lost-record check. It leaves out the cap, norm errors and
challengers.

| One candidate, all players equal | First version | Now leads | Lead survives the check | Same three when players differ |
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
| Is attendance neutral? | Half the field played 10 matches and half 40. The short half won 78% on plain averages if players were equal and 55% if they differed. Pooling toward an assumed spread gave 57% and 39%. The balanced score gave 53% and 48%, without choosing worse winners. The shorter record of two equal stars won 42–48%. | Each rule has a bias. Decision 1 is open. |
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
| Do achievements double count? | Added to decisive weight, they gave the player who was present 56% against an equal. A bonus for taking part gave 66%. | Report without points |
| How often is anyone separated? | With 8 matches each, 0–5%. With 40, 7–32%, and the separated leader was truly best 95–98% of the time. | Expect close results and say so. These rates assume known, independent, normal noise. |
| How wide can weight ranges be? | The leader survived every corner of a ±5% range 88–89% of the time, ±20% 58–59%, and 0.2 to 0.5 only 27%. | Agree narrow ranges, or most awards become reversals |

## Engineering choices

These follow from the Constitution and the tests above. They need review, not a preference from
the owner. None has been tested on real players.

- One credit per action. Six separate evidence states. No choosing between disputed sources.
- Norms from outside the club, by role played, measured after the cap, with their own error
  carried into the result.
- Evidence counted per field and per session, kept separate from admission. A session is a run
  of matches with no gap longer than a fixed length, set before the window opens.
- All rivals compared at once, a fixed list of alternatives, a fixed order of outcomes, no random
  draws and no dependence on the order of candidates.
- Symmetric context, credited once, with the leader reported both with and without it.

## Decisions for approval

These are value judgements that data cannot settle. **None is approved.** Recommendations are
starting points. The [Phase 2 decisions](phase-2.md#decisions-for-approval) on dates, categories,
forfeits, playing time and data sharing also stay open.

| # | Decision | Recommendation | Main alternative |
|---|---|---|---|
| 1 | **Purpose.** What the award recognizes, and how evidence affects it. | None yet. The balanced score favors longer records among equally good performers. | The plain average as the result, with uncertainty used only to defer. It favors short records. |
| 2 | **Positional equivalence.** What makes roles equal, which players form the norm, how universal and role-specific parts balance. | Equally unusual for the role counts equally. Agree narrow ranges without names in view. | Separate awards by role |
| 3 | **Consistency.** How much one extraordinary match may count, and whether a long slump matters between close candidates. | A mild cap, with results by period shown | No cap, so peaks count in full |
| 4 | **Evidence standards.** Acceptable error, minimum evidence per window and role, treatment of exits. | Choose the acceptable advantage, then derive the minimum | A fixed number of matches |
| 5 | **Cost of lost evidence.** An honest player can lose a lead they earned. | Defer when it could change the winner. Contenders below the readable minimum neither win nor block. | Award the leader and disclose the doubt |
| 6 | **Unsupported roles.** What happens while a role cannot be judged. | Hold cross-role awards. Use the plausible-value test for single appearances. | Recognition within supported roles only |
| 7 | **Context.** What counts as decisive, who records it, what a missing record means, the total limit. | The owner records it before kickoff. Unrecorded matches count normally. One small limit for all context. If the leader must also lead without context, context can block an award but never settle a close one. Decide which is meant. | No context until 3B shows it is recorded reliably. This leaves part of Article 5 unmet. |
| 8 | **Achievements and adaptability** | Report the contribution without points, once a rule for describing it is agreed | A capped credit in close results, with its overlap with decisive weight defined |
| 9 | **Resolution.** Confidence level, and what each outcome awards. | Separated: award. Close and stable: award, naming the comparable players. Reversal or not supported: defer. Exact tie: share. A single eligible candidate: undecided. | A vote limited to the comparable players |
| 10 | **Outside research.** Whether to collect other clubs for norms. | Decide after the [3B feasibility result](phase-3b.md#5-role-norms) | Accept role-specific recognition only |
| 11 | **Governance.** Consent, sharing, appeals, corrections, version freeze, release. | Freeze before a window opens, after independent review. Keep release separate. Those choosing weights may be candidates, so choose before seeing results. | None proposed |
| 12 | **Private application first.** The [roadmap](../ARCHITECTURE.md#roadmap-and-decision-boundaries) holds the API and dashboard until these decisions are made. A review suggested allowing private match history, coverage and labelled source comparisons sooner, without personal credit or rankings. | None. It would change the roadmap, privacy and sharing. | Keep the current order |

## Implementation plan

1. **Record** this draft and its open questions. Phase 3B can proceed, because it changes no rule.
2. **3B · Evidence.** Follow the [plan](phase-3b.md). Declare each test and its failure rule first.
3. **3C · Method on synthetic data**, after decisions 1–9. Add pure functions under
   `backend/app/judging/` and a versioned methodology file. Use no real players until the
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
- Both options in decision 1 are compared on that basis, including when noise is misjudged.
- Losing records never improves a player's outcome beyond the agreed tolerance. Cover several
  players at once, whole missing matches, a completely lost field and yes-or-no statistics.
- Adding an overlapping count, relabelling a match afterwards or renaming players changes nothing.
- Unknown replaced by zero is detected. Disputed values never appear as credit.
- Role switches, safe passing, shot padding, correlated skills, changing line-ups, unequal evidence
  and weights inside the approved ranges are covered, along with the cases above.

## Remaining limitations

- **Personal attribution is unverified.** Everything else depends on it.
- **The noise in a record must be known.** If short records are 25% noisier than assumed, they
  take 64% of leads among equal players. If they are 20% less noisy, 40%. Nothing stored can
  settle this yet.
- **The complete method is untested.** The cap, norms, sessions, lost records and outcomes were
  simulated separately or in part.
- **Norms may be out of reach.** At the stored rate, 107 people seen once would take about 50
  matches for forwards or midfielders, 214 for defenders and 1,070 for keepers. This illustrates
  the workload under assumed reliability. It is not a target, and ten matches make it rough.
- **Reliability is barely known.** The stored rating gives 0.20, or 0.12–0.28 when one person or
  match is left out. That range is not a confidence interval. Without disputed rows it gives
  0.15, and completed passes drop from 0.62 to 0.05. A lasting recording error looks exactly like
  skill. With ten people, even 100 matches each would leave a true 0.20 looking like anything
  from 0.08 to 0.32.
- **Equal merit across roles is an assumption.** If ordinary keepers are better than ordinary
  forwards, role norms hide it. Unrecorded work such as marking stays invisible.
- **The balanced score depends on who is a candidate.** Withdrawing one other candidate changed
  the leader in about 1% of trials. Fix the list by an agreed rule.
- **Opportunity is only partly neutral.** Chances depend on teammates and tactics. Someone who
  missed a promotion for personal reasons is never marked down for it, but gains no decisive
  weight. If they played well, their shorter record also lowers their balanced score.
- **The simulations are simple.** Performances are mostly normal and their noise is known. They
  compare methods and expose weaknesses. They calibrate nothing and show no real player's chances.
- **Ten candidates are few.** No method creates separation that the matches do not contain.

Background: [visible uncertainty in league tables](https://www.bristol.ac.uk/media-library/sites/cmm/migrated/documents/statistical-issues-for-league-tables1.pdf),
[estimating values and ranks together](https://rss.onlinelibrary.wiley.com/doi/abs/10.1111/1467-9868.00135),
[joint comparisons of ranks](https://doi.org/10.1093/restud/rdad006),
[sensitivity analysis for missing data](https://www.nationalacademies.org/read/12955/chapter/7).
