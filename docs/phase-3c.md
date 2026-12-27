# Phase 3C: synthetic judging method

**2026-12-27 · Reviewed as an experiment. The scoring gate remains closed.**
The [approved decisions](judging-methodology.md#approved-decisions) govern. No threshold,
formula, contender rule or award has been approved here.

## Reproduce the experiments

Run `uv sync --locked`, then `uv run --frozen python scripts/synthetic_method.py`.
Append experiment names such as `thin_records controlling gap_range assumptions` for a subset.
The [script](../scripts/synthetic_method.py) fixes scenario settings and seeds 0–999 per row.
Use the reviewed Git revision, locked dependencies and Python 3.12.14 to reproduce these tables.
The [tests](../backend/tests/test_method.py) check invariants and smoke-test the script.

The [method](../backend/app/judging/method.py) revalidates identifiers and experimental rules
at entry. It has no database, collector, application caller or real-match adapter. Synthetic
prefixes guard against accidental use. They cannot prove where numbers came from.

**Scope.** Each scenario supplies one preselected window of invented appearances. The method
assumes admission, positive participation, own-pro attribution, pre-match declarations and
distinct action families. It does not implement club or calendar selection, category filtering,
the real pilot gate, control reconstruction, or an evidence archive. Those assumptions leave
parts of steps 1–4 and 13 of the [procedure](judging-methodology.md#evaluation-procedure)
untested. Keep the original inputs, superseded revisions, effective input and rules fingerprints,
method version and scenario code together. A digest alone cannot reconstruct any of them.
The [policy](../backend/app/judging/policy.py) still excludes the pilot for everyone, including
after corrections. No stored match enters these experiments.

## Method

- Each scenario sets all numbers explicitly. The method uses time-weighted, capped rates
  relative to role expectations. It estimates no additional actions for missed time. Short
  exposures can still produce extreme rates. Universal contribution and role comparability
  need validation. Role scaling assumes independent components.
- The latest revision replaces copies. Conflicting revisions, ambiguous playing order,
  contradictory recorded stakes and repeated action labels are refused. Labels cannot
  detect the same action under different names. Cover and achievement use mean quality.
  Context has a separate limit and shares a further limit with both extras.
- A missing or disputed component earns no direct credit. Readable components are reweighted.
  Sensitivity checks use adverse values for the leader and favorable values for every rival.
  They vary unknown roles, stakes, duration and claims. Separate bounds on ordinary and
  context-weighted means can be conservative. Unknown time with a known count admits the
  full match cap. A wholly unreadable rival has no uncertainty estimate and blocks separation.
- Chance uses pooled match and session variation. No measurable variation yields no
  separation. The nominal two-sided normal comparison checks every rival against the adverse
  merit gap. [Hung and Fithian](https://arxiv.org/abs/1610.03944) and
  [Sood](https://arxiv.org/abs/2503.01065) motivate the comparison under model assumptions.
  Their guarantees do not establish calibration with estimated pooled variance, clipping,
  selective missingness or correlated teammates. The detectability check is a heuristic.
  Frozen alternatives can only weaken the conclusion. Context-off diagnostics belong outside
  that list. The experiments specify no production alternative set.

## What 3C had to show

| [Requirement](judging-methodology.md#what-3c-must-show) | Evidence and limits |
|---|---|
| Fair awards by role | The designated strong player separated in about 50–52% of full-coverage seasons by role. That tests power in this generator. Equal-player fairness across roles and coverage is unproved. |
| Fair awards by attendance | Short records led 76% of the time among ten equals. All seven separations favored short records. With two level leaders the short half took about 54% of separations. Too few to establish parity. |
| No gain from stopping | Failed in this simulation. Checking after four matches and every four thereafter raised one equal player's lead rate from 9.3% to 35.5% and separation from 0 to 1%. |
| No gain from losing records | Failed for unseen loss and some visible loss. See [lost records](#lost-records). |
| No bonus for more cover or achievement | One and eight occasions of identical quality gave the same merit. Access to an opportunity and its quality remain unvalidated. |
| Repeats, corrections, order and states | Tested on synthetic fixtures. True zero, unreadable states and inapplicability stay distinct. |
| ANY | Extra actions change neither merit nor uncertainty. [Lost opportunity](#time-spent-on-any) is unresolved. |
| Slumps, context and limits | Symmetry and limits have fixture checks. No magnitude or tolerance is approved. |
| Remaining coverage | Controller switches, autonomous play after departure, reliable roles, padding, correlated skills and full shared-match loss need further validation. [Phase 3A](phase-3a.md#what-the-scenarios-showed) covers earlier scenarios. |

## Results

Ten players unless stated. Each rate over 1,000 seasons has Monte Carlo standard error at
most 1.6 percentage points. Conditional rates use only the separated subset and can be much
less precise. Comparisons reuse seeds. In the differing-player scenarios, latent levels have
standard deviation 0.5 and a match varies by 1 before clipping. The inputs are continuous
Gaussian proxies that can even be negative. No figure predicts this club's results.

### How often is anyone separated?

| Nominal level | Two tied leaders, false separation | Differing players, 8 matches each | 24 | 60 |
|---|---|---|---|---|
| 5% | 5.6–7.6% | 2.0% | 5.9% | 16.7% |
| 10% | 10.9–13.3% | 4.8% | 11.0% | 23.7% |
| 20% | 19.5–23.4% | 10.9% | 19.0% | 33.8% |

The nominal level is neither a guaranteed false-separation rate nor the chance that a
reported leader is wrong. At 10% and eight matches, only 48 of 1,000 differing-player
seasons separated anyone. The best latent player led in 31 of those 48. At 60 matches
the conditional success rate was about 97%. These are scenarios, not validated monthly or
annual standards. The [close-result rule](judging-methodology.md#outcomes) remains open.

### Lost records

One of two level leaders loses 3 of 24 matches. With full records that player separated
in 6.7% of seasons and either player in about 13%. Weakest now means lowest capped,
role-weighted performance. The earlier experiment used unweighted raw averages.

| Range per component | Affected player separated after losing 3 weakest | After 3 random | Unsupported after random loss | Newly separated after losing weakest |
|---|---|---|---|---|
| ±1.0 | 5.7% | 2.7% | 40.4% | 2/1,000 |
| ±1.5 | 3.9% | 1.4% | 57.2% | 0/1,000 |
| ±2.0 | 2.6% | 0.6% | 68.6% | 0/1,000 |

A lower aggregate rate can hide a gain in a particular season. The bounds only cover their
assumed range, and the pool is re-estimated on visible evidence. With ±1.5, losing eight
weakest matches visibly raised the affected player's raw lead rate from 48.9% to 89.4%,
but only 0.1% separated. If the same matches vanished **without a trace**, 36.1% separated.
[Continuity checks](phase-3b.md#7-lost-evidence-and-continuity) and independent participation
records matter. These trials do not establish complete coverage or safe bounds.

### Who is a contender?

The same ten regulars play 40 matches in each paired scenario. Guests are forwards drawn
from the same ability distribution. Earlier runs also changed the regulars' match draws.

| Guests | Anyone separated | Truly best among separations | A guest separated |
|---|---|---|---|
| None | 166/1,000 | 94.6% | 0% |
| 1 with 1 match | 64/1,000 | 81.2% | 1.5% |
| 3 with 1 match | 33/1,000 | 51.5% | 2.5% |
| 3 with 4 matches | 45/1,000 | 82.2% | 1.8% |

With three one-match guests, 25 of the 33 separations went to guests. Only 17 of the 33
separated players were truly best. Pooling can lend apparent precision to a thin record.
Treating every appearance as a contender is a stress test. Decision 4 still requires an
evidence standard sensitive to opportunities, independence, reliability and role coverage.
An appearance cutoff is ruled out.

### Time spent on ANY

Decision 11 keeps actions through other characters separate. The experiment multiplies
one equal forward's own-pro counts by the remaining time fraction in all 24 matches.

| Assumed time controlling others | They lead | They are separated |
|---|---|---|
| None | 11.1% | 0.1% |
| 5% | 3.7% | 0.1% |
| 10% | 1.0% | 0% |
| 20% | 0.1% | 0% |
| 20%, also removed from exposure | 11.1% | 0.1% |

Dividing by the same fraction cancels the assumed loss mechanically. This shows a possible
opportunity bias, with too few separations to validate fairness. Actual opportunity loss,
AI activity, controller changes and the appropriate denominator are unknown. No stored field
has been validated for this adjustment. Keep extra actions out of credit and blame, measure
own-pro exposure independently and stress unresolved gaps under decision 5.

### Unmeasured defending

With defending unreadable, about 99–100% of seasons were unsupported in this setup.
That depends on the range and role weights. Decision 5 requires sensitivity to consequential
gaps. It prescribes no fixed deferral percentage.

### Size of each influence

| Scenario | Observed effect |
|---|---|
| Four straight below-average matches, slump weight 1 | Twenty poor then twenty good matches cost about 0.08 against steady play at the same latent average. Scattered poor matches had little effect. |
| Three decisive performances | The heroic player led a stronger rival about 10% without extra weight. With weight 3 this rose to 17% at a limit of 0.1 and 34% at 0.3. With weight 6 and an effectively inactive cap it reached 76%. |
| Six decisive opportunities | One of ten equals led about 12–15% of the time against a simulated baseline of 12%. |
| Cover and achievement | At 0.05 each a player led an equal rival 61% of the time and a stronger rival 16%. At 0.2 each those rates reached 89% and 46%. |

### When assumptions are wrong

Two tied leaders at a nominal 10% level. Each separation is a false positive.

| Scenario | False separations |
|---|---|
| Baseline, 24 / 60 matches | 13.3% / 11.4% |
| Heavier tails, 24 matches | 13.4% |
| One / eight matches per session | 11.1% / 14.3% |
| Double the leaders' within-session noise standard deviation, 24 matches | 22.8% |
| Independent role-component norm errors of 0.3 spreads, undeclared / declared, 40 matches | 35.5% / 10.5% |

Pooling understates the uncertainty of unusually variable leaders here. The calculation treats
players as independent and omits uncertainty from slumps, cover and achievements. Its linear
role-error cancellation can break under partial fields and caps. It stresses merit under gaps
while holding the observed error estimate fixed. A validated confidence procedure must address
these effects and report unconditional false separation separately from accuracy given separation.

## Decisions this informs

[Owner decisions](judging-methodology.md#owner-decisions-still-open) include contender
qualification, tolerable error and abstention, close results, window boundaries, plausible
ranges and combined limits. Evidence still needs to establish personal attribution, opportunity
on ANY, defensive and goalkeeper coverage, role norms and continuity. No result here opens
the blind trial, authorizes collection or hosting, or permits real-data scoring.
