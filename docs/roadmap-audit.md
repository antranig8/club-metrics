# ClubMetrics development audit

**30 December 2026** · [Audited main at `793bb43`](https://github.com/antranig8/club-metrics/commit/793bb43c80f04148524d39df623c80f577d9e6f5) · [Roadmap](../ARCHITECTURE.md#roadmap-and-decision-boundaries) · [Scoring prerequisites](judging-methodology.md#prerequisites-for-scoring)

[Phase review](#roadmap-against-the-implementation) · [Product walkthrough](#what-works-today) · [Audit findings](#what-the-audit-found) · [Award blockers](#why-the-award-board-is-still-empty) · [Next steps](#recommended-order-of-work) · [Verification](#verification-and-limits)

## Where the project stands

**ClubMetrics has a working match archive and a usable dashboard. Phase 3B, evidence
validation, is the critical path to awards.** The system can preserve a match after it
disappears from EA's recent results, show corrections and explain why two counts disagree.
It cannot yet establish which person deserves credit for those actions. Of 36 catalogued
statistics, five support an internal cross-check and **zero qualify for individual merit**.

The phase numbers understate the progress on the product. The first versions of the read
API and dashboard already work, and a hosted collector has run. The synthetic judging
method also passed review. The two remaining release stages, a blind trial and a separately
approved release, both depend on evidence that is still missing.

| Goal | Readiness | What counts as the next success |
|---|---|---|
| Keep and browse club history | Working | Establish which matches the archive covers for January and account for losses. |
| Collect without a player present | Trial demonstrated, current state uncertain | Reconcile the conflicting trial dates and verify both schedules, the deployed revision and the last classified run. |
| Explain individual performances | Partial | Validate a statistic for a particular role and control setup on independent evidence. |
| Compare positions fairly | Blocked | Establish credible measures and independent benchmarks for every material role, especially defenders and keepers. |
| Name a monthly or annual winner | Blocked | Freeze reviewed rules, complete an anonymous trial, then pass independent review and owner release. |

**Before January, confirm that collection covers the whole month.** Preserve the
starting season counter and any context that cannot be recovered later.
The next judging milestone is an anonymized report on the predeclared checks, including
failures and exclusions. A successful report could eliminate bad assumptions even if it
leaves every statistic unvalidated.

## Roadmap against the implementation

| Phase | Assessment | What is in the repository and what remains |
|---|---|---|
| [1 · Collection](phase-1.md) | Delivered | [Collector](../backend/app/ingestion/collector.py) and [store](../backend/app/ingestion/store.py) support backfill, repeated polls, atomic match writes, revision history and retry of rejected records. EA supplies about ten recent matches per category. Earlier history cannot be reconstructed from totals. |
| [A · Operation](deployment.md#the-trial) | Trial | Two [schedules](../deploy/collector/vercel.json) alternate every 90 minutes, collecting and classifying in the same run. Expiry and club checks limit unattended use. Long-term collection and EA access remain unresolved. |
| [2 · Judging foundation](phase-2.md) | Delivered with limits | [Rule version 3](../backend/app/judging/classification.py) records category, completion, phase before kickoff and progression effect separately. It retains prior conclusions and exposes uncertainty. Division mappings, transitions and resets still need independent observations. |
| [2B · Statistical validation](phase-2b.md) | Tools delivered | A [catalogue](../backend/app/judging/statistics.py), [source comparisons](../backend/app/judging/participation.py) and [screen checks](../backend/app/judging/validation.py) preserve disagreement and missing values. Personal attribution remains open. |
| [3A · Methodology](phase-3a.md) | Research complete | The [constitution](judging-constitution.md) and [decisions 1–26](judging-methodology.md#approved-decisions) separate merit from confidence. One early formula changed merit with attendance and was ruled out. Numerical rules remain open. |
| [3B · Evidence](phase-3b.md#archive-first) | **Current** | A technical pilot and an exploratory recount exist. [PR #23](https://github.com/antranig8/club-metrics/pull/23) merged the safeguards for nine frozen checks. The repository contains no accepted result from opening the reserved matches. |
| [3C · Synthetic method](phase-3c.md) | Closed for synthetic research | [Version 5](../backend/app/judging/method.py) evaluates invented appearances and explains deferrals. Fairness gaps remain. No approved parameters, frozen production rules file or real-match adapter exist. |
| [3D · Blind trial](judging-methodology.md#prerequisites-for-scoring) | Blocked | Requires independently reviewed evidence, frozen rules and a finished, previously unevaluated window with identities hidden. The sealed 3B checks answer a different question. |
| [3E · Release](judging-methodology.md#prerequisites-for-scoring) | Blocked | Requires independent verification and a separate owner decision. Define appeals, corrections, retention and how to distinguish an override from an analytical result. |
| [4 · Read API](../backend/app/api/server.py) | First version delivered | Eight archive GET routes cover overview, matches, match detail, statistics, players, profile and two roster formats. Sessions are separate. There is no awards feed. |
| [5 · Dashboard](app-design/README.md#what-is-built) | First version delivered | Club, match, player, catalogue and Ballon d'Or pages work. The approved board has empty places. Standings, Player of the Month results, leaderboards and comparisons remain gated. |
| [6 · Operations](operations.md) | Partial | Role checks, continuity warnings, [backup and restore](../backend/app/db/backup.py) and [encrypted copies](../backend/app/db/offsite.py) exist. The trial accepts no outside monitor or independent copy. Longer use needs a decision on those risks and a tested recovery routine. |

## What works today

### From EA to a corrected match

The [CLI](../backend/app/main.py) runs one Python collector against one configured club.
It requests league, playoff and friendly windows separately and retains season, career
and member snapshots under their own sources. A database lock prevents overlapping writes.
Refusals and rate limits can pause later processes. A malformed match can be quarantined
while subsequent matches continue.

The [13 application tables](../backend/app/db/models.py) preserve raw responses, nullable
statistics, stable identifiers, prior match versions and run history. A correction can
change a conclusion. The read side checks whether the latest classification still fits
the evidence and withholds stale conclusions. The four [migrations](../backend/migrations/versions/)
reach `0004`, which protects manual observations from collector writes.

### What a squad member can learn

The [React pages](../frontend/src/pages.tsx) show club results by competition, recent form,
freshness, possible gaps, match corrections and player appearance histories. Match history
already filters by month, competition and result. A profile shows recorded time and broad
roles. Known shirt numbers come from the squad. The [Ballon d'Or page](../frontend/src/awards.tsx)
explains the process and displays the roster without assigning merit.

The [reader](../backend/app/api/archive.py) can expose seven counting fields on a released
appearance. Five have a possible cross-check and two are named tackle fields. A single
agreed value requires exact agreement and consistency checks. A pass discrepancy of up to
two can group rows for research but cannot make the two counts equal.

Two limits matter for planning the next dashboard release.

- [Identity and notice rules](private-app.md#withdrawal-and-notice) can hide someone across
  lists, aliases and direct links. A shared or recycled name can prevent a profile link.
  New members still need notice and a way to withdraw.
- [The evidence hold](private-app.md#protecting-people-and-the-pilot) can hide a player's
  entire statistical row after the cutoff. One qualifying screen entry releases the whole
  row. A newly collected match can therefore show its result while the player numbers stay
  hidden. The app's hold and the research seal protect different things. Any future change
  to the hold should keep blind evidence protected without making screenshots a condition
  of ordinary match collection.

## What the audit found

### 1. The January collection plan has conflicting records

The [deployment log](deployment.md#the-trial) records the first hosted run on 28 December,
four matches added and a later pause of both schedules. It names Neon as the main archive
and gives an expiry of **11 January 2027 at 02:00 UTC**. The [README](../README.md)
describes the trial as running until 11 January. That end would leave most of January
outside the scheduled trial.

A separate local commit, `7f6b7da` on `operations/extend-trial`, reports a restart on
30 December at 01:59 UTC and an extension to **1 February at 08:00 UTC**. It was outside
the audited main branch. The new end would cover the January cutoff with three hours to
spare. Neither record establishes the live settings.

**Resolve first.** Compare the approved period with the deployed collector's
`UNATTENDED_UNTIL`, both schedule end times and the latest normal run. Confirm the club,
migration, classification, rejections and overlap. Record a single verified account in
the [deployment log](deployment.md). Until reconciled, avoid a second collector or
assuming the month is covered. Keep the local archive intact.

### 2. A successful sync can miss a known loss

In a fresh PostgreSQL 18 database I ran the repository's [synthetic archive](../scripts/synthetic_archive.py)
with a fixed clock of 30 December 2026, 05:00 UTC. It deliberately omits match 20. The
overview showed **29 league games counted, 28 stored and zero detected league shortfalls**.

The [detector](../backend/app/ingestion/continuity.py) looks for growth in the gap between
the counter and stored games. It needs a baseline after the [one-hour settling period](../backend/app/judging/timeline.py).
The four pre-loss snapshots were each taken 50 minutes after a league match. The first
usable reading already included the loss.

| Controlled replay of the same readings | Missing games reported |
|---|---:|
| Original fourth confirmation, 50 minutes after play | 0 |
| Fourth confirmation moved to 59 minutes | 0 |
| Fourth confirmation moved to 60 minutes | 1 |

Only that confirmation time changed in memory. This reproduces a limit on detection before
the first settled reading. It gives no estimate of live losses. Subtracting the two totals
directly would also count games played before archiving began.

**Recommended change.** Show whether a period has a usable starting and ending reading.
Add a regression test for both versions of the fixture beside the [existing loss tests](../backend/tests/test_operations.py).
Keep coverage unknown when either boundary is missing. Reconcile playoffs separately
because the league counter cannot account for them.

### 3. Browsing a month and deciding award eligibility use different clocks

The [month filter](../frontend/src/text.ts) uses the viewer's time zone. I ran it in UTC,
New York and Los Angeles. January began at 00:00, 05:00 and 08:00 UTC respectively. A
timestamp of 1 January at 04:30 UTC appeared in January for the UTC viewer and December
for the other two. This is expected for local browsing.

The [award window](judging-methodology.md#award-windows) uses the actual final whistle in
Eastern Time. EA's timestamp remains unverified as that instant. A future award query
needs its own reviewed window logic and tests around midnight, daylight saving changes
and uncertain end times. Reusing the dashboard selection could change eligibility.

### 4. Some planning documents describe earlier releases

| Older description | Evidence to use for planning |
|---|---|
| The [architecture](../ARCHITECTURE.md) describes a single-computer app and a synthetic-only API. The [design guide](app-design/README.md#what-is-real) describes owner-only hosting. | The [deployment record](deployment.md#who-can-open-it) documents approval for a public descriptive site and migration of the archive. [Hosted code](../backend/app/api/hosted.py) supports public, platform login and key access. Live access today was not checked. |
| [Operations](operations.md#tested-and-untested) calls a hosted collector untested. | The later [trial record](deployment.md#the-trial) documents the first successful Vercel collection. Long-term reliability is still unknown. |
| [Application plans](private-app.md#next-slices) list a date filter as future work. | Month filtering is implemented. A season progression view and owner export remain candidates for feedback. |
| The [inventory](data-inventory.md) introduction says no club screen comparison has occurred. | The [pilot](phase-3b.md#pilot-result) compared one match. It changed what is known about failure modes without qualifying any statistic for merit. |

Keep the architecture as the phase map, the deployment log as the operating record and
the methodology as the sole record of judging decisions. Link to those sources when
updating the older summaries. This audit is a dated comparison.

## Why the award board is still empty

### Counting an action and crediting a person

The [catalogue](data-inventory.md#counting-statistics) contains five internally
cross-checkable fields (goals, shots, assists, completed passes and attempted passes),
two named-only tackle fields, 12 inferred, 13 experimental and four contradictory fields.
The contradictory ones are possession lost, possession won, tackles won and saves.

The [technical pilot](phase-3b.md#pilot-result) shows the risk in a season total.
One screen showed **14 completed passes**. The event count also gave 14, while the
named field gave **83**. Another player had a goal and 93 minutes on screen but zero
seconds in the archive. Automatically trusting either source or filling blanks with zero
could change who leads. The [evidence policy](../backend/app/judging/policy.py) excludes
the entire pilot from awards, including references and confidence.

The [approved rules](judging-methodology.md#approved-decisions) cover league and playoff
matches, including reliable portions of shortened games or early exits. Friendlies stay
in the archive for research and history. Only actual playing time can count.

The approved approach judges each person's own pro. The ANY slot lets a person control
other characters. A surplus cannot establish who was on ANY, who controlled an action,
or how much opportunity someone lost. Work through other characters stays separate for
research. EA's rating and man of the match earn no merit.

### The evidence available for Phase 3B

These figures come from the [declared cohort](phase-3b.md#archive-first) and the
[reviewed recount](https://github.com/antranig8/club-metrics/pull/23). They describe
the study sample only. No private records were opened for this audit.

| Evidence | What it can tell us |
|---|---|
| 10 discovery matches plus the technical pilot, across three sessions | On 96 ordinary rows, goals, shots and assists agreed in all 38, 60 and 29 nonzero comparisons respectively. On 19 rows with surplus passes they disagreed in 4, 11 and 4 cases. Those matches suggested the hypotheses, so they cannot confirm them independently. |
| Opponents in the opened sample | 22 forwards and 25 midfielders give exploratory comparisons. Five defenders in two matches and one goalkeeper cannot establish credible benchmarks for those roles. |
| 16 reserved matches, seven in one session and nine in another | The nine checks can disprove interpretations. Two sessions with returning players provide little evidence of a low error rate, even if every check passes. The declared set contains no playoffs. |

### What the simulations settled

The [synthetic method](phase-3c.md#the-method) evaluates actual playing time against role
expectations, limits secondary credit, tests gaps against every rival and distinguishes
confirmed, provisional and undetermined outcomes. It can defer when the evidence is too
weak to separate the leaders. It cannot promote a better-documented runner-up.

[Remaining failures](phase-3c.md#requirements) include rare-role and short-record
advantages, stopping after a strong run, padded statistics and losses without a trace.
In one [invented comparison](phase-3c.md#enough-evidence), equally able players with 24
matches led those with 60 in 73% of trials. That figure measures who appeared ahead.
Confirmation requires a separate check. Even a provisional leaderboard could therefore
favor shorter records. The rate cannot be extrapolated to this squad.

[Draft PR #17](https://github.com/antranig8/club-metrics/pull/17) proposes numerical
rules, routine screenshots and allowing a provisional leader to win. It remains outside
main. The current [outcome rules](judging-methodology.md#outcomes) defer a provisional
result. Reconcile or retire the draft before using it for decisions.

## Recommended order of work

### Before and during January 2027

1. **Verify continuity first.** Resolve the schedule record above. Preserve a settled
   season counter before the first match and after the last, then reconcile changes
   against stored league matches. Record gaps, rejected records, delayed updates,
   season resets and playoff coverage. The month needs an accountable match list.
2. **Protect the boundaries.** January runs from `2027-01-01 05:00 UTC` inclusive to
   `2027-02-01 05:00 UTC` exclusive. Preserve actual end times near either cutoff.
   December stays outside the monthly award. January is the first evidence window.
   It carries no promise of a winner.
3. **Collect only missing context manually.** Use the archive for routine tracking.
   For agreed validation sessions, record pre-kickoff stakes, ANY assignments, role
   switches and requested cover. Prioritize consented defender and goalkeeper evidence.
   Keep missed observations unknown and record how often they occur.

### Finish Phase 3B

1. **Reconcile the stores.** [PR #23](https://github.com/antranig8/club-metrics/pull/23)
   records independent acceptance of the checks and seal at [`13f0936`](https://github.com/antranig8/club-metrics/commit/13f09366ca7e26d8f68759b4b1c7d85a48bdec35).
   Confirm matching keys and revisions, the 11 admitted matches, both reserved sessions
   and their presence together in the intended store. The main merge has a different
   commit ID. The [opening tool](../scripts/archive_seal.py) checks the exact checkout.
2. **Obtain specific approval for one attempt.** The owner names the reviewed commit
   and reconciled record digest. Follow the [read-only procedure](phase-3b.md#opening-once)
   once. An interruption counts. Preserve the attempt and submit anonymized totals,
   exclusions and failures for review. Avoid `evidence` and `validate` on sealed stores.
3. **Review the remaining questions separately.** Pair the [three summaries](phase-3b.md#unpaired-screens)
   under their original rule and test [possession](phase-3b.md#possession) with separate
   approval. Lift the seal through review before refreshing full-archive readiness.
   Reserve new sessions for new hypotheses.
4. **Decide what the evidence supports.** Verify personal attribution, actual roles,
   errors shared within a session, early exits and overlapping counts such as goals and
   shots. For each material role, establish an independent benchmark or mark it
   unsupported. Keep cross-role awards deferred if defending or goalkeeping remains
   unsupported. Additional clubs or outside datasets need separate permission.

### From evidence to a release

| Order | Work remaining | Completion test |
|---|---|---|
| 1 · Owner decisions | Resolve [thin records, sustained excellence, evidence sufficiency, tolerable error, unmeasured work, context, limits and annual dates](judging-methodology.md#owner-decisions-still-open). | Decisions and remaining unknowns are explicit in the methodology. No appearance quota or weight is inferred from a simulation. |
| 2 · Calibrate on invented windows | Use measured error ranges to rerun fairness and sensitivity tests. Add controller changes, AI after departures and wrong role labels. Test missing evidence against every contender. | Independent review can explain the trade-off between false awards and deferrals for monthly and annual windows separately. |
| 3 · Freeze and implement | Version approved rules before real comparisons. Build the reviewed path from eligible matches to inputs, including pilot exclusions, pre-kickoff declarations, source revisions, end times and a reproducible audit record. | The same frozen inputs reproduce the same result. Corrections preserve earlier analyses. A complete list of known losses accompanies the window. |
| 4 · Run 3D privately | Use a finished, unevaluated window with hidden names and verify the result independently. | Reviewers can reconstruct each contribution, exclusion, uncertainty and reason for deferral. Until 3D every real result stays undetermined. |
| 5 · Release through 3E | Agree on publication, review, appeals, correction and override handling. Obtain separate owner approval before exposing results. | The API and dashboard can explain a confirmed result or a deferral without exposing private records. Overrides remain visibly distinct. |

The annual Ballon d'Or is targeted for **August–September 2027**. Its start and cutoff
remain open. Reliable December evidence may count toward it. Monthly prizes add no
points to the annual award, and an interim annual leader is never the final winner by
virtue of holding first place.

### Product and operations work that can proceed separately

- **Dashboard.** Gather feedback on the released views. Prioritize period coverage,
  progression history and a scoped owner export. Measure how the overview performs as
  the archive grows because it currently reads appearances across the club's history.
- **Decisions before expansion.** Resolve [player totals and display of EA opinions](private-app.md#decisions-needed)
  separately. Leaderboards, side-by-side comparisons, award history and sharing graphics
  need their own decisions. The [approved artwork](awards-center/README.md) settles appearance.
- **Reliability.** Review the trial's missed runs, overlap, resource use and recovery
  exposure. The owner chose Vercel and Neon alone for the trial. Outside alerts and
  off-host copies remain optional. Rehearse restoration with the correct grants, holds
  and withdrawal settings. Set retention and revisit EA access before longer operation.

## Verification and limits

I tested a clean export of `793bb43` with synthetic fixtures and disposable local databases.

| Check | Result |
|---|---|
| Locked Python environment, CLI help, Ruff lint and format | Passed on Python 3.12.14. Alembic has one head, `0004`. |
| PostgreSQL 16.15 and 18.6 | **599 passed, one opt-in live EA test skipped on each version.** Both reported the same Starlette test-client deprecation warning. |
| Synthetic PostgreSQL 18 run | Fresh migration and schema check passed. Ten cycles stored 35 matches and 161 player rows. Classification produced 126 conclusions and added zero on repeat. The restricted reader served the built page, session and all eight archive routes. Held and visible rows behaved as expected. The counter limitation is documented above. |
| Frontend on Node 24.14.1 | Clean install, regenerated API types identical, **17 tests passed**, TypeScript and production build passed. |
| [GitHub Actions on audited main](https://github.com/antranig8/club-metrics/actions/runs/52684957007) | PostgreSQL 16, PostgreSQL 18, client and container image jobs all passed. |

**Scope limits.** I skipped live EA requests, local container execution, browser and
production deployment checks, private archive inspection and a full rerun of the research
simulations. Historical samples and simulation figures come from the linked project
records. The sealed matches stayed closed. No schedules, production data, judging rules
or player results were changed.
