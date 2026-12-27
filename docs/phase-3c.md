# Phase 3C: synthetic judging method

**2026-12-27 · First version, awaiting independent review.** The whole
[procedure](judging-methodology.md#evaluation-procedure) runs on invented players. No number is
approved, nothing scores a real player, and no result names an award winner.

| Part | What it does |
|---|---|
| [`method.py`](../backend/app/judging/method.py) | Pure functions from appearances to one outcome. No database, collector, file or clock. |
| [`synthetic_method.py`](../scripts/synthetic_method.py) | Experiments on whole seasons, about four minutes for all. Name one or more to run only those. |
| [`test_method.py`](../backend/tests/test_method.py) | One test for each approved decision and safeguard |

**Boundary.** Only `synthetic-` identifiers are accepted. There is no adapter for stored matches,
and nothing in the application imports the method. Every open number is a required setting, so
none can slip in as a default. The only possible status is `experimental`. No rules file ships,
because its numbers would look like a proposal. The experiments state their own.

## Method

Each choice below fits the approved decisions and is **proposed**, not approved.

- **One match.** Compare each count with what the role expects in the time played, divide by the
  role's usual spread, combine by role and cap. Short matches count less and are never projected.
- **One window.** Average by time played, so volume changes certainty and not merit. Context,
  cover and achievement are separate, limited parts with one shared limit.
- **Cover and achievement** use average quality. More occasions add nothing.
- **Gaps** are left out of the main result, then set to the plausible worst for the leader and best for
  every rival at once. An unknown role is tried as each role. A role without rules blocks.
- **Chance** is estimated from matches and sessions, pooled over everyone, so one lucky
  match rarely looks certain. Errors in role norms cancel between people in the same role.
- **Separated** means the lead exceeds chance against every rival with the gaps at their worst. The
  leader needs no correction for the number of rivals, a result
  [proved](https://arxiv.org/abs/1610.03944) for independent, normal results and
  [extended](https://arxiv.org/abs/2503.01065) to unequal amounts of evidence.
- **Work through ANY** is kept in the output and never read by the method.

The experiments changed two of these. Correcting for every pair of players rarely separated
anyone. Testing gaps and chance apart let a player gain by losing weak records.

## What 3C had to show

| [Requirement](judging-methodology.md#what-3c-must-show) | Result |
|---|---|
| Fair awards by role | **Holds when everything is measured.** The best player was separated in 50–52% of seasons in every role. |
| Fair awards by attendance | **Mostly.** Of two level leaders, the one with fewer matches took 54% of separated results. Among ten equals, short records *lead* 76% of the time, but someone is separated in under 1%. |
| No gain from stopping early | **Mostly.** Stopping after four strong matches raised leads from 9% to 36%, and separated results from 0% to 1%. |
| No gain from losing records | **Only if the loss is visible.** See [below](#lost-records). |
| No attendance bonus through cover or achievement | Holds. One and eight occasions gave the same result. |
| Repeats, corrections and order | Holds, by test |
| ANY, good or bad, changes nothing | Holds, by test. It has a [side effect](#time-spent-on-any). |
| Long slump against steady play | A candidate rule works weakly. See [below](#size-of-each-influence). |
| Symmetric context inside every limit | Holds, by test |
| Zero never replaces unknown | Holds, by test |
| Safe passing, shot padding, correlated skills | **Not tested here.** [Phase 3A](phase-3a.md#what-the-scenarios-showed) found that no calculation detects padding. |

## Results

Ten players unless stated, 1,000 seasons for each figure, so a percentage can be off by up to 3 points.
Real differences between players are assumed to be 0.5, where one match varies by 1. These figures
compare rules. They predict nothing about this club.

### How often is anyone separated?

| Accepted risk | Two level leaders, wrongly separated | Players differ: 8 matches each | 24 | 60 |
|---|---|---|---|---|
| 5% | 6–8% | 2% | 6% | 17% |
| 10% | 11–13% | 5% | 11% | 24% |
| 20% | 20–23% | 11% | 19% | 34% |

The setting is close to the real risk, slightly low. With 60 matches the separated leader was truly
best 94–98% of the time. With 8 matches it was 65–75%. **Under this standard, most months and most
years would end without a separated leader.** Whether a stable but close leader can ever be awarded
is still [open](judging-methodology.md#outcomes).

### Lost records

One of two level leaders loses 3 of 24 matches. With nothing lost they are separated in 6.7% of seasons.

| Plausible range for a gap | They lose their 3 weakest | They lose 3 at random | Then not supported |
|---|---|---|---|
| ±1.0 | 5.4% | 2.7% | 40% |
| ±1.5 | 3.7% | 1.4% | 57% |
| ±2.0 | 2.3% | 0.6% | 69% |

Honest losses cost certainty, as decision 5 implies. **If the matches vanish without a trace, losing the
weakest 8 raised separated results from 7% to 34%.** Nothing in the method can see that. Only a
complete list of who played can, from [continuity checks](phase-3b.md#7-lost-evidence-and-continuity).

### Who is a contender?

Ten regulars with 40 matches each, joined by guests.

| Guests | Anyone separated | Separated leader truly best | A guest is separated |
|---|---|---|---|
| None | 17% | 95% | 0% |
| 1 with 1 match | 7% | 87% | 1.2% |
| 3 with 1 match | 2% | 45% | 1.6% |
| 3 with 4 matches | 5% | 78% | 2.1% |

**Three people seen once remove most awards.** This version treats everyone as a contender, the
strictest reading of decision 4. The owner needs to settle this before any trial.

### Time spent on ANY

Decision 11 leaves out actions through other characters. While a person controls others, their own
pro does less. One of ten equals should lead 10% of the time.

| Share of the match spent on others | They lead |
|---|---|
| None | 11% |
| 5% | 4% |
| 10% | 1% |
| 20% | 0.1% |
| 20%, known and removed from their time | 11% |

The size depends on the statistic. It is large for frequent actions such as passes. No stored
EA field shows that time. **Without it, the exclusion quietly penalizes whoever takes ANY**, which decision 5 does
not allow. Either measure that time, or treat it as a gap.

### Unmeasured defending

With defending unreadable, 99–100% of seasons were not supported, whoever was best. That is the
approved behavior and matches [today's evidence](data-inventory.md).

### Size of each influence

| Setting | Effect |
|---|---|
| Slump rule: four in a row below the role's average, weight 1 | Twenty poor then twenty good matches cost 0.08 against steady play with the same average. Scattered poor matches cost nothing. Short records lead slightly more often, 78% instead of 76%. |
| Decisive match at weight 3 | Three heroic matches led a clearly better season 17% of the time with a limit of 0.1, 34% with 0.3 and, at weight 6, 76% with none. Without extra weight it was 10%. **The limit matters more than the weight.** |
| Having more decisive matches | Equal players with six led 12–15% of the time instead of 12% |
| Cover and achievement at 0.05 each | Led an equal rival 61% of the time instead of 51%, and a better one 16% instead of 11% |
| Same at 0.2 each | 89% and 46%. Too large to be "small". |

### When assumptions are wrong

Two level leaders, accepted risk 10%.

| Case | Wrongly separated |
|---|---|
| As assumed | 11–13% |
| More extreme matches, or 1 or 8 matches per session | 11–14% |
| Role norms wrong by 0.3 spreads, not declared | **36%** |
| The same error, declared | 10% |

Role norms need an honest uncertainty more than they need precision.

## Decisions this informs

All stay [open](judging-methodology.md#owner-decisions-still-open).

1. **Who is a contender.** It decides whether awards are possible at all.
2. **Accepted risk of a wrong leader.** 10% separated someone in 5% of 8-match months and 24% of
   60-match seasons.
3. **Time on ANY.** Measure it, or treat it as a gap.
4. **Plausible range for a gap,** and whether every match a person played can be listed.
5. **Limits** for context, cover and achievement. Values near 0.05–0.1 behaved as "small" here.

## Limits

- Counts are normal and independent. Real counts are small whole numbers, and statistics overlap.
- Chance ignores the slump rule, cover and achievement. It treats teammates as unrelated.
- Matches are weighted by time. A context weight for opponents is not separated from stakes.
- Cover and achievement quality is given. How to evidence it is [open](phase-3b.md#6-decisive-matches).
- Fixed alternatives are tested as code, not as a proposed list.
- Attribution, role norms and defending still need [Phase 3B](phase-3b.md). Nothing here replaces that.
