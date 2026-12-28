# Phase 3C: candidate method and calibration

**2026-12-28 · Candidate `synthetic-3c-v3`, awaiting independent review. The scoring gate remains
closed.** The [approved decisions](judging-methodology.md#approved-decisions) govern. Every number
below is an experimental parameter from invented seasons. None is approved, and none predicts this
club's results. No stored match enters these experiments.

## Summary

- **One method serves both awards.** It judges the average role-relative match, lowers it for long
  poor spells, adds small bounded credit for context, cover and achievements, and then asks how
  likely it is that someone else is truly better.
- **Confirmed leaders are usually right, and rare.** With 24 matches each and known role benchmarks,
  6.6% of seasons end confirmed at an accepted risk of 10%, and 94% of those are right. At 20% it is
  13.2%, with 95% right. Most months would end provisional.
- **Thin records no longer decide anything.** Beside three one-match guests, 52% of confirmations
  under version 2's rule are right, against 98% for the candidate.
- **Evidence limits the award more than the method does.** Realistic uncertainty about what is
  normal for each role cuts confirmations from 6.6% to about 1%. An unvalidated defending statistic
  leaves 95% of seasons undetermined.
- **Two weaknesses cannot be solved by rules.** Poor matches that vanish without a trace, and
  own-pro actions lost to controlling others, both mislead the method unless they are noticed.

## The method

The [code](../backend/app/judging/method.py) is pure functions without defaults, and accepts only
synthetic identifiers.

1. **A match result.** Each validated statistic is compared with what the role is expected to
   produce in the time played, in units of its normal spread. The role's weights give one average,
   scaled by its own measured spread and capped once. Unreadable statistics are left out, never set
   to zero.
2. **Merit.** The time-weighted average of match results, less the average shortfall of whole poor
   spells, plus context, cover and achievement within one shared limit.
3. **Evidence.** The standard error of that average, from variation between matches and between
   sessions. Someone less predictable than the group gets their own larger error. It decides who is
   [qualified](judging-methodology.md#approved-decisions) and never touches merit.
4. **Gaps.** Every unreadable value takes its plausible worst for the leader and best for everyone
   else at once. If a qualified rival could then lead, the result is undetermined.
5. **Risk.** For each rival, the chance of a higher true level, with gaps still against the leader.
   The less is known of someone, the closer to the group they are assumed to be ([Paule and
   Mandel](https://doi.org/10.6028/jres.087.022) estimate the group). The chances are added up, so
   all rivals count together. This assumption serves the risk only. Merit is never adjusted.
6. **Outcome.** [Confirmed, provisional or undetermined](judging-methodology.md#outcomes). Frozen
   alternative rules can weaken it, never strengthen it. An owner override is stored beside the
   analysis and changes nothing in it.

## Recommended settings

| Setting | Value | Why this, and not something simpler |
|---|---|---|
| Role weights | 6 for the core of a role, 2 for supporting work, 1 for the rest | [Rewards excellence about equally in every role](#role-weights). Equal weights and role-only weights do not fit the policy. |
| Cap per match | 3 role spreads | Stops one absurd value. It rarely acts otherwise. |
| Poor spells | Length 8, weight 1 | The average alone cannot see a slump. [Length hardly matters](#consistency). |
| Decisive match | Weight 1.5, moving merit by at most 0.1 | [The limit does the work](#size-of-each-influence). A weight of 3 changes nothing. |
| Cover, achievement | At most 0.05 each | Separates equals, not a clearly better rival |
| All three together | At most 0.15 | Prevents stacking |
| Plausible gap | ±1 spread | An assumption. [Real gaps need measuring](#missing-and-lost-evidence). |
| Qualified | Standard error of at most 0.4 | [No one-match leader](#qualification-and-stopping), without counting matches |
| Accepted risk | 20% for a month, 10% for the year | [The owner's choice](#how-often-an-award-could-be-given). All other tables use 10%. |

| Role | Core, sharing 6 | 2 each | 1 each |
|---|---|---|---|
| Forward | Finishing, creation | Possession | Progression, defending |
| Midfielder | Creation, progression | Possession, defending | Finishing |
| Defender | Defending | Progression, possession | Finishing, creation |
| Goalkeeper | Goalkeeping | | Progression, possession |

## Results

Ten players in ordinary roles, 1,000 seasons per row. True levels have a standard deviation of 0.5
and a match varies by 1 around them, with 30% of that shared within a session of four. Rates have a
standard error of at most 1.6 points. *Rightly* means the truly best player, as a share of the
confirmed seasons. Where few are confirmed, that share is rough.

### How often an award could be given

| Matches each | Shown leader truly best | Risk 5% | Risk 10% | Risk 20% | Risk 30% |
|---|---|---|---|---|---|
| 8 | 9.5% | 1.0% (100%) | 1.6% (81%) | 3.5% (71%) | 4.6% (67%) |
| 16 | 44.1% | 2.2% (100%) | 3.7% (100%) | 8.9% (90%) | 12.6% (85%) |
| 24 | 59.8% | 3.3% (97%) | 6.6% (94%) | 13.2% (95%) | 20.8% (91%) |
| 60 | 73.9% | 17.6% (98%) | 24.8% (96%) | 36.1% (94%) | 47.2% (91%) |
| 100 | 79.0% | 26.5% (99%) | 34.0% (99%) | 46.3% (97%) | 55.9% (93%) |
| 24, two exactly level at the top | | 11.5% | 22.1% | 39.2% | 55.0% |

From 16 matches, confirmed leaders are right about as often as the accepted risk promises, or more.
With 8 they are not, except at 5%, so a thin month needs caution. **Two exactly level leaders are
the worst case.** Either can lead by chance, so one is confirmed about twice as often as the nominal
risk.

### Thin records

Confirmed at 10%, and in brackets how often rightly.

| Players | Each rival alone, as in version 2 | All rivals, everyone equally variable | Candidate |
|---|---|---|---|
| 24 matches each | 10.2% (93%) | 9.4% (95%) | 6.6% (94%) |
| Half with 10, half with 40 | 5.8% (93%) | 5.8% (93%) | 3.6% (94%) |
| 40 each, and 3 guests with 1 | 3.1% (52%) | 4.8% (98%) | 4.3% (98%) |
| Two level at the top | 10.4% | 26.0% | 22.1% |
| The same, both twice as variable | 19.0% | 33.7% | 23.1% |

**The gain is specific.** With equal records version 2's simpler rule confirms more at similar
accuracy, and separates level leaders wrongly half as often. It fails once anyone has a thin record,
which is the normal case for a club. Giving variable players their own error costs some
confirmations and limits wrong ones where it matters.

### Qualification and stopping

| Largest error allowed | A one-match guest is shown as leader | 8 matches each: undetermined | 24 each: undetermined | One of ten equals stops after a strong run: leads | Confirmed |
|---|---|---|---|---|---|
| 0.3 | 0% | 97.1% | 22.2% | 5.3% | 0% |
| **0.4** | 0% | 72.6% | 0% | 7.3% | 0% |
| 0.5 | 0% | 40.0% | 0% | 10.5% | 0% |
| None | 54.6% | 0% | 0% | 37.7% | 0% |

A fair share for the stopper is 10%. Without a limit, stopping early pays. At 0.4 it does not.
Players qualify through information, so the same matches count for more when spread over sessions:

| Matches × per session | 8 × 4 | 8 × 1 | 12 × 4 | 12 × 2 | 16 × 4 | 24 × 4 |
|---|---|---|---|---|---|---|
| Players qualified | 20% | 72% | 42% | 80% | 72% | 93% |

**Unequal records still matter for the shown leader.** Among equals, players with 24 matches lead
73% of the time against others with 60, because a shorter average swings further. Below the limit it
turns around: those with 10 lead 23% of the time against 40. Almost nobody is confirmed in either
case (0.1% or less). A provisional leader must therefore be shown with the evidence behind it.

### Role weights

Someone equally exceptional at the core work of their role, among nine ordinary others.

| Weights | Forward leads | Midfielder | Defender | Goalkeeper | A defender's gain from one spread of creation |
|---|---|---|---|---|---|
| Equal | 51.2% | 52.1% | 30.0% | 40.1% | +0.45 |
| Role's own work only | 85.5% | 81.3% | 86.9% | 92.3% | none |
| 3 for each core domain | 75.2% | 72.1% | 56.1% | 72.3% | +0.23 |
| **Candidate** | 76.6% | 73.8% | 77.8% | 84.1% | +0.15 |

Role-only weights are fairest to specialists and ignore a defender's assists, which decision 2 rules
out. The first draft gave 3 to each core domain. It shortchanged defenders, whose core is one
domain. The candidate leads with the same person as that draft in 94% of mixed squads.

Scaling each role by its **measured** spread matters too. Real statistics rise and fall together.
Assuming they are independent at a correlation of 0.4 overstates everyone's variation and leaves
four in ten seasons without a qualified leader. No role gained from it in this test.

### Role benchmarks

Decision 16 approves a hybrid. Here the club's style moves what each role can produce by 0.3, and
outsiders are seen at the rate in the archive, where keepers are almost absent.

| Benchmark from | Outside matches | Shown leader truly best | The only keeper leads (fair 10%) | Confirmed | Two level leaders in different roles: confirmed |
|---|---|---|---|---|---|
| Club | | 39.3% | 7.1% | 0.2% | 0.2% |
| Others | 10 | 39.0% | 22.3% | 0.1% | 6.3% |
| **Both** | 10 | 42.2% | 7.9% | 0.6% | 2.5% |
| Others | 100 | 46.4% | 12.7% | 1.3% | 14.9% |
| **Both** | 100 | 46.0% | 8.9% | 1.3% | 9.5% |
| Both, uncertainty ignored | 100 | 46.0% | 8.9% | 6.9% | 24.8% |

The hybrid is the fairest to rare roles and the safest with many outside matches. **Even it leaves
about 1% of seasons confirmed.** Ignoring the uncertainty would restore the awards and confirm a
quarter of level leaders. Until benchmarks are much better known, expect provisional results across
roles.

### Missing and lost evidence

One of two level leaders loses some of 24 matches. With nothing lost they are confirmed in 11.2%.

| They lose | Known as | They lead | Undetermined | They are confirmed |
|---|---|---|---|---|
| 3 at random | Theirs | 48.0% | 52.9% | 2.3% |
| 3 weakest | Theirs | 74.6% | 53.0% | 8.7% |
| 8 weakest | Theirs | 91.9% | 82.5% | 1.2% |
| 8 weakest | Lost, not whose | 91.9% | 96.4% | 0% |
| **8 weakest** | **Not known at all** | 91.9% | 0% | **55.9%** |

Known losses gain nothing. Unknown ones do, so the [continuity
check](phase-3b.md#7-lost-evidence-and-continuity) is a condition for any award. Halving the
plausible gap raises the 1.2% to 10.3%, so that range must be measured, not guessed. A match known
to be lost needs an empty appearance for everyone who may have played.

What an unvalidated statistic costs, with 60 matches each:

| Not validated | Undetermined | Confirmed |
|---|---|---|
| Nothing | 0% | 24.8% |
| Off-ball work, if it had weight 1 | 69.3% | 3.8% |
| Goalkeeping | 70.3% | 4.6% |
| Defending | 95.3% | 0.1% |
| Possession | 96.7% | 0.1% |
| All but attacking work and progression | 100% | 0% |

Off-ball work therefore has no weight. It is named as unmeasured beside every result.

### ANY and lost opportunity

The best of ten players controls others and loses some own-pro actions in every match.

| Actions lost | Treated as plausible | They lead | They are confirmed | Someone else is confirmed | Undetermined |
|---|---|---|---|---|---|
| None | No | 94.5% | 38.6% | 0% | 0% |
| 10% | No | 50.0% | 1.5% | 0.8% | 0% |
| 20% | No | 2.6% | 0% | 2.2% | 0% |
| 10% | Yes | 50.0% | 1.5% | 0% | 44.5% |
| 20% | Yes | 2.6% | 0% | 0% | 91.9% |

A small unnoticed loss is enough to hide the best player. Decision 17 rules out compensation. The
candidate can instead raise that player's upper range, which prevents a wrong award and never adds
merit. It stays off until [Phase 3B](phase-3b.md#2-personal-attribution) shows a loss, because the
current data can neither show nor exclude one of this size.

### Consistency

Change in merit against steady play with the same average of 0.5.

| Rule | Every fourth match poor | 20 poor, then 20 good | 20 good, then 20 poor | Two level leaders confirmed | Leader truly best |
|---|---|---|---|---|---|
| Average alone | 0 | −0.01 | −0.01 | 13.1% | 59.4% |
| Spells of 4 | 0 | −0.13 | −0.14 | 19.1% | 59.9% |
| **Spells of 8** | 0 | −0.13 | −0.14 | 22.1% | 59.8% |
| Spells of 12 | 0 | −0.12 | −0.12 | 24.8% | 59.6% |
| Spells of 8, twice the weight | 0 | −0.25 | −0.27 | 25.0% | 59.5% |

A long slump costs something whenever it happens, and scattered poor matches cost nothing. This
component exists for decisions 3 and 19, not for accuracy. It leaves accuracy unchanged and makes
level leaders more often look apart. **If the owner is content with the average alone, dropping it
is simpler.**

### Size of each influence

How often someone with every secondary credit leads one rival.

| Limits: context, cover, achievement, together | Equal rival | Better by 0.25 | By 0.5 | By 1.0 |
|---|---|---|---|---|
| None | 50.1% | 19.6% | 5.1% | 0% |
| **0.1, 0.05, 0.05, 0.15** | 62.2% | 32.0% | 10.1% | 0.1% |
| 0.1, 0.1, 0.1, 0.3 | 71.1% | 43.7% | 16.4% | 0.8% |
| 0.3, 0.2, 0.2, 0.7 | 91.2% | 75.3% | 50.9% | 9.5% |

The candidate tips close cases and leaves a clearly better rival ahead. More occasions of the same
quality add nothing.

### If the assumptions are wrong

| Case, 24 matches each | Two level leaders confirmed | Confirmed (rightly) |
|---|---|---|
| As assumed | 22.1% | 6.6% (94%) |
| Extreme matches more common | 24.6% | 5.9% (95%) |
| One match per session | 23.2% | 17.4% (95%) |
| Eight matches per session | 18.6% | 3.7% (87%) |
| Players differ half as much | 22.1% | 0.2% (100%) |
| Players differ twice as much | 22.1% | 33.7% (99%) |

How much the players really differ is unknown and decides how often anyone is confirmed.

## What did not work

- **Version 2's slump rule** counted runs of four poor matches. A 20-match slump cost 0.03, too
  little to see.
- **Testing each rival alone** let thin records win or veto. Adding only a qualification limit let
  the guests veto almost every award, in a prototype that is not kept.
- **The first error estimate left out the spell component.** Level leaders were confirmed 34% of the
  time at 10%. Merit repeats the noise of a poor spell, so the risk now does too.
- **Counting benchmark uncertainty against a player's qualification** meant the only keeper could
  never lead. It now enters the risk of a comparison between roles instead.
- **Weighting every domain equally**, and 3 points per core domain. See [role
  weights](#role-weights).

## Requirements

| [Requirement](judging-methodology.md#what-3c-must-show) | Result |
|---|---|
| Fair by role | Equal players lead 9.6–10.5% per place in every role. Specialists lead 74–84%. Benchmarks and coverage remain the real obstacle. |
| Fair by attendance | Confirmation does not favor short records. The shown leader can. |
| No gain from stopping | Met at the recommended limit in this scenario |
| No gain from losing records | Met for known losses. **Not met** for unknown ones. |
| No bonus for more cover or achievement | Met |
| Repeats, corrections, order, names, states | Met in tests |
| Work through other characters | Changes nothing. Lost opportunity is **unresolved**. |
| Slumps, context and limits | Met. Sizes need approval. |
| Not covered | Real control changes, AI play after an exit, wrong role labels, padding, and correlated teammates |

## Limits

- The seasons are normal, players are independent, and levels never change. Real football is none of
  these.
- The method assumes admitted matches, correct attribution, known roles and declared stakes. It
  implements none of the steps that establish them. The pilot exclusion stays in the
  [policy](../backend/app/judging/policy.py).
- The risk leaves out uncertainty in cover, achievement and the group estimate itself. With few or
  very similar players that estimate is weak.
- Confirmation is about underlying level. Someone can have had the best month by luck, and the
  method will call that provisional.
- Real input would be undetermined today, because no statistic is
  [validated](judging-methodology.md#approved-decisions).

## Reproduce

```sh
uv sync --locked
uv run --frozen python scripts/synthetic_method.py
uv run --frozen python scripts/synthetic_method.py confidence weights
```

Seeds are fixed at 0–999 per row, with Python 3.12.14. The full set takes about 15 minutes on ten
processes. [Tests](../backend/tests/test_method.py) pin the invariants and run every experiment
briefly. Earlier versions of this page hold version 2 and its results.
