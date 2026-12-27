# Independent Phase 1 review

**2026-12-27 · Ready for classification research. Hosted acceptance remains open.**
The local collector preserves enough match evidence to start studying progression.
The current sample cannot support defensible rankings. See the [verified inventory](data-inventory.md)
for field mappings and coverage.

The initial review compared Claude's untracked implementation with the plan at
`f40f940`. The collector was committed as `553d1fc` and its tests and CI as
`ef8299b`. [PR #1](https://github.com/antranig8/club-metrics/pull/1) records the
final reviewed revision and hosted validation.

## Findings and corrections

| Priority | Reproduced problem | Change and verification |
|---|---|---|
| High | An old rejected payload could replace a newer accepted correction after it left EA's window. Reusing a match ID in another category could rewrite history. | Recovery only fills absent views. Conflicting categories are quarantined. Tests verify the accepted score and raw payload survive. |
| High | A shared hash made a second tracked club skip corrections to its side of a match. | Refresh already tracked sides in the same transaction. Tested both scores, one revision and no duplicate participants. |
| High | An empty roster counted as synced. A malformed match ID could block later matches. A partially unreadable membership list could mark valid members inactive. | Retain usable data, mark structurally incomplete rosters suspect on every poll, validate IDs and member entries, and persist field warnings. Negative counts become unknown. |
| High | Integration tests dropped the entire public schema of any configured database with `test` in its name. | Use a unique test schema and pass the same engine to Alembic. A public control table survived and the temporary schema was removed. |
| Medium | Late matches produced backward gap intervals. Empty progression records could look fresh. Long refusal streaks could overflow. | Check forward time order, reject unusable progression and bound exponential backoff. Regression tests cover each case. |
| Efficiency | Unchanged windows attempted an insert and row lock per match. | Compare hashes once per club/category. Four forced replays fell from 281 SQL statements to 116 and from 53 match insert attempts to zero. |

The independent PR review found two more issues in `8f6b82a`. Shutdown during a retry
could send another request early, and some final responses lost their requested pause.
Cancellation now interrupts the run and explicit waits carry over to the worker. Negative
progression counters now remain unknown and cannot confirm a snapshot by themselves.
Six additional regression cases failed before these fixes and passed afterward.

## Initial local verification

- **87 tests passed** on Windows, Python 3.12.14 and PostgreSQL 16.15, including the
  opt-in live test. Seven targeted database regressions failed on the original code
  before fixes. Fresh Alembic upgrade, downgrade/upgrade, schema drift check, Ruff,
  locked dependency check, wheel build and non-editable CLI install passed.
- **Four public clubs** yielded 53 matches and 248 tracked player rows across all three
  categories. Reimporting the captured responses into a fresh database reproduced the
  records. Repeating them added no matches, player rows, revisions or snapshots.
- **Process interruption** during the second player of match four left three complete
  matches and six rows. Restart marked the abandoned run interrupted and inserted the
  other seven matches. A further retry inserted none.
- **Database outage** during a worker exercise caused a failed cycle. After PostgreSQL
  restarted, the same worker resumed. A local dump and restore recovered all 12 synthetic
  matches and 24 rows. Schema and CLI health checks passed on the restored database.

The original notes separately reported 42 matches and 188 player rows, mutation checks
and contradictions between the all-time and current-season leaderboards. Those counts
are excluded from this sample. The collector uses the current-season lookup for progression.

## Remaining decisions and risks

1. **Before unattended deployment**, the owner should review EA access terms and choose
   hosting, budget and private access. Test a backfill from the intended network.
   Confirm persistent storage, restart, alerting,
   backup and restore, then capture a real match while the owner is offline.
2. **Before classification**, collect the intended club and record its private baseline.
   Validate division codes, points, chances and resets against timed observations.
   Cached or delayed updates, missing leaderboard entries and the ten-match window can
   leave multiple plausible histories. A fresh sync cannot prove completeness.
3. **Before judging**, agree on season boundaries, DNF, friendlies, zero/partial play,
   role changes and corrections. Resolve ambiguous cases with the group. No formula,
   thresholds or weights were selected. The [methodology](judging-methodology.md) records later decisions.

The current package boundaries suit one club. New imports still issue several statements
per participant. At five-minute intervals a club can generate about 105,000 run records
per year. Measure status queries, unresolved rejection retries and storage growth before
scaling. Keep raw evidence private and agree on retention before pruning. PostgreSQL
cannot retain some malformed payloads such as embedded NULs. Such failures remain
visible in run errors and logs. Revisions preserve distinct facts, not a complete replay
of every observation.
