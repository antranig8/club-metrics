# Phase 3A: methodology research

**2026-12-27 · Merged research. It compares methods and approves none.** The approved policy,
the procedure and the open decisions are in the [methodology](judging-methodology.md). Missing
evidence is collected under [Phase 3B](phase-3b.md).

## Exploratory methods

The simulations predate most owner decisions. They test ideas and do not simulate the approved
policy as a whole.

**Balanced score.** A plain average can favor short records when choosing the highest value because
short records vary more by chance. The simulations therefore also test a confidence-adjusted score:

> (player's average − evidence-weighted candidate average) ÷ √(estimated between-player variance
> + expected noise variance of the player's average)

With identical averages of 0.60 over 10 and 40 matches, and eight others averaging zero over
20, the scores are 1.29 and 2.04. For below-average play the effect reverses. This direct effect
of volume rules the balanced score out as a judging method. It remains a research comparison
only and cannot determine merit, break a tie or veto an outcome.

**Lost-record check.** Average the readable records as they are, with their smaller evidence count.
Then suppose the leader lost their weakest records and everyone else lost their strongest, all at
once. If the leader changes, the result is not supported. This is a **sensitivity check, not a
worst-case bound**. It assumes normal variation. If a yes-or-no statistic is "no" in 40% of matches
and exactly those are lost, its average moves by 0.82 where the check allows 0.64.

**Confidence.** The script calculates the chance of having the highest underlying level under
independent normal noise. A real report would say how often the same player leads when sessions and
norms are redrawn. The first does not validate the second.

**Fixed alternatives.** The script checks every corner of a weight range. Corners are enough only
while results change in proportion to the weights. With nonlinear steps such as capping, test
values inside the range too.

## Status after review

| Concern | What the research established | Status |
|---|---|---|
| Personal attribution and coverage | Nothing new. [Phase 3B](phase-3b.md) plans the evidence. | **Open.** Blocks awards. |
| Roles and outside norms | Workload, label errors and wrong spreads were measured. No role comparison is validated. | **Open.** Blocks cross-role awards. |
| Attendance neutrality | The balanced score changes merit with volume. Plain averages and some decision checks favor short records. | **Partial.** Test the full decision process. |
| Selective loss of records | One check covers leader and challengers together. Whole missing matches and a completely lost field are untested. | **Partial** |
| Cap and context | The size of the cap changes the effect of decisive matches. Achievement and cover remain untested. | **Partial** |
| Outcome definitions | Fixed order, independent of the order of candidates. Not tested with session, norm and role errors together. | **Partial** |
| Reliability report | Independently recounted with identical results, then corrected | Reproduced. Exploratory only. |

## What the scenarios showed

[The script](../scripts/methodology_scenarios.py) uses synthetic players only. Run it with
`uv run --frozen python scripts/methodology_scenarios.py`. Unless stated, there are ten
candidates. They either do not differ at all, or differ so that one appearance has a
reliability of 0.2, meaning a fifth of its variation reflects the player.

The script compares earlier drafts. Its “revised” and “decisions” scenarios use the
exploratory balanced score.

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
| Can stopping early pay? | After a strong run, 16–20% with minimums of 5–10 matches and 11% with 20. | The minimum was the main defence. A fixed one is [ruled out](judging-methodology.md#approved-decisions), so the evidence standard must replace it. |
| Can easy matches pay? | One of ten equals playing the easier half won 28–63%. Compared with teammates in each match, 10%. | Fixed alternative, or the main result if difficulty proves material. It cannot compare groups who never share a match. |
| Who bears lost evidence? | Where players differ, losing 12 of 20 records at random left 2% keeping a lead instead of 10%. In 23% of trials the affected player might have been a hidden winner. | Decide [who can win and who can block](judging-methodology.md#owner-decisions-still-open) |
| Is a disputed source safe? | Taking the higher source gave 30–45% where it was wrong. | Never choose a source |
| Can every role win? | With everything known, the best player won 69–72% whatever their role. On today's fields, 32% for a defender and 19% for a keeper. With one outfield weighting, 56–66%. | Role-specific parts, and no award on today's fields |
| Do wrong assumptions matter? | Role spreads wrong by 20% cost 4–5 points. Ignoring that attack and passing go together moved keepers from 10% to 8% of awards. If keepers truly differ half as much, the best of them won 48%. | Measure spread and overlap |
| How many outside players? | With 30 people seen ten times, forwards' share of awards still moved by ±11 points. Matching that with people seen once needs about 107 per role. | See [limitations](#remaining-limitations) |
| Is the listed role safe? | An average forward listed as a defender won 100% on today's fields, 47% with capped fields, and 0% once defending counted. Listed correctly, 1%. | Check labels. Judge no role before its work is measured. |
| Is covering a role fair? | With an assumed cost for an unfamiliar role, one of two equals won 5% when judged by usual role, 35% by role played and 65% with a bonus. | Role played. The real cost in this club is unknown, so a bonus for cover must stay small. |
| What does a cap reward? | Steady play beat equally good but streaky play 53% of the time with a cap at 3 and 62% at 2. Against rare peaks with the same average, 68% and 82%. Thirty results of 0.50 tie with fifteen of −0.25 followed by fifteen of 1.25 at every cap tested. | A cap limits peaks and cannot see a slump. It must fit the approved balance of the two. |
| How big can decisive weight be? | Three heroic matches overtook a far better season 11% of the time at weight 1.5, 23% at 2 and 53% at 3. With matches capped at 3 this was 7%, 14% and 39%, and at 2 it was 3%, 6% and 19%. Labelling afterwards, or paying only for good matches, gave 17% at weight 2 instead of 10%. | Symmetric, recorded first. Choose the weight and the cap together. |
| Do achievements double count? | Added to decisive weight, they gave the player who was present 56% against an equal. A bonus for taking part gave 66%. | Test recognition without duplicate credit |
| How often is anyone separated? | With 8 matches each, 0–5%. With 40, 7–32%, and the separated leader was truly best 95–98% of the time. | Expect close results and say so. These rates assume known, independent, normal noise. |
| How wide can weight ranges be? | The leader survived every corner of a ±5% range 88–89% of the time, ±20% 58–59%, and 0.2 to 0.5 only 27%. | Agree narrow ranges, or most awards become reversals |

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
