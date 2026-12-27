# Phase 2B independent review

**2026-12-27 · Ready for Phase 3 design after review, merge and passing main CI.**
Individual evaluation is blocked. The [Constitution](judging-constitution.md) governs
all decisions. No scoring rules or thresholds were approved.

## Attribution

Reviewed `974bcf7` against the merged Phase 2 foundation. A separate recount parsed
the four raw event buckets on both sides of ten archived league matches. The 116
positive-time appearances came from 58 IDs. Both teams share the same match.

- Seven rows had eight zero named counts despite event activity. All seven had a
  nonzero exit indicator. Neither the cause nor an individual penalty follows.
- Seventeen rows had 18–87 more completed passes in the named field than in codes
  215 + 153. Sixteen of sixteen sides with fewer than eleven positive-time rows and
  no zeroed row had exactly one such surplus. The sole eleven-player side had none.
  Of the other three sides, one had a surplus.
- On the 17 sides without zeroed rows, the correlation between unfilled slots
  (11 minus positive-time rows) and excess attempts on the surplus row was 0.908.
  Omitting each match in turn gave 0.896–0.941. Two IDs supplied ten of the 17
  surplus rows. This is descriptive. Headcount does not measure time under AI control.
- Event goals summed to the score on 17/20 sides. Named goals did so on 19/20.
  Selecting on completed-pass discrepancy alone and using named goals on those rows
  reproduced 20/20. Five goals on three sides account for the event shortfall.
  This comparison uses the same data that suggested the hypothesis.
- For all 20 sides the seven named totals also summed to the corresponding raw
  team aggregates. These fields provide no independent check of who performed an action.

**AI contributions are plausible and unproven.** Other explanations include one person
controlling multiple players, team bookkeeping attached to a designated account,
different event definitions, missing event coverage and handoffs after disconnection.
The pattern on sides without zeroed rows weakens an exit-only explanation. A screen
matching one source distinguishes displayed totals on that occasion. It cannot show
who controlled the action. Compare repeated sessions with different control assignments,
full and short rosters, and independently logged actions. Keep failures.

Mean EA ratings were 6.70 on surplus rows and 7.35 on the other 92 nonzeroed rows.
The original model's 16/17 negative residuals lack a reproducible specification in the
repository. Role, player, match result and contribution differ. Do not correct or
attribute a rating based on this association.

## Statistical checks

The [inventory](data-inventory.md) covers 36 entries. Five internally cross-checkable
fields, two named-only tackle counts, twelve inferred, thirteen experimental and four
contradictory. No individual mapping has been validated against a paired performance
screen. The original 92-row subset was selected for agreement. For example, 56/56
shots agreed there, compared with 62/75 across all nonzero pairs.

| Hypothesis tested on stored rows | Recount |
|---|---|
| Tackle attempts equal 0 + 1 or 163 + 164 | 23/85 and 10/85 selected, 23/108 and 10/107 overall |
| Completed tackles equal 164 | 54/60 selected, 55/80 overall |
| 217 equals 13 + 18 | 66/66 |
| 218 equals 14 + 19 | 26/27, rising to 27/27 with 47 and 167 |
| 157 equals 36 + 37 | 33/33 |
| Length breakdown equals 215, or 215 + 153 | 96/116 and 111/116 |
| Penalties conceded and won agree across teams | 3/4 nonzero comparisons. Insufficient to label 203. |

Identities can hold for several meanings. Candidate labels came from the prior
[community research](https://github.com/Interactive-63/eafc-pro-clubs-api-research),
[screen discussion](https://github.com/Interactive-63/eafc-pro-clubs-api-research/issues/1)
and [API project](https://github.com/1erkandogan/fc27-clubs-api). No external corpus
was replayed. Discovery and fitting on these rows remain exploratory.

## Scope checks

Private owner captures corroborated six season totals on the current leaderboard.
At that observation **currentDivision 2 corresponded to Division 1**, with zero
of 22 points toward Elite. Leaderboard points were different. One pairing cannot
establish a universal offset, an Elite code or the rules for moving between divisions.
The owner confirmed promotion after the latest match, without subsequent play.
That supplies post-match context only. No kickoff phase was inferred from it.

All 72 visible squad values matched `members/stats` by displayed ID. Only 33 of
36 comparable values matched `members/career/stats`. Season appearances differed
from squad appearances for four of five matching display names. The cumulative
archetype panel has no match key or verified period. None of these screens supplies
a match-level event comparison. Identifiers and originals remain private.

## Corrections and remaining decisions

- `evidence` keeps both sources for disputes. Pass tolerance only groups rows.
  Unchecked tackles, impossible totals and unsupported zeros cannot supply measurements.
  `inflated` describes a pass surplus only. No appearance earns or loses merit for it.
- `validate` separates time cohorts, friendlies, unknown categories, EA roles and
  observed roles. It exposes source-specific support, unmatched entries, snapshot
  IDs, match hashes and input fingerprints. The [manual workflow](in-game-validation.md)
  was exercised against a restored database with synthetic entries and corrections.
- Phase 3 can design explanations, role comparisons, uncertainty and checks for
  double counting. Production needs the [remaining decisions](judging-methodology.md#prerequisites-for-scoring),
  reliable coverage, independently checked attribution, and sufficient evidence by
  role, especially defenders and keepers. Only 16 defender rows and one keeper row
  were available. Excluding disputed players or rewarding coverage would bias opportunity.
- The [verification proposal](in-game-validation.md#how-much-is-enough) remains open.
  Require independent review of new mappings. No automatic promotion or substitution.
