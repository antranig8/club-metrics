# Operating collection

**2026-12-27 · The owner approved [a two-week trial](deployment.md#the-trial) of scheduled collection. EA access is unresolved.**
How collection can run without a person starting it, what remains to be approved, and what to do
when it fails. Provider facts were read on this date and change often.

## Decisions needed

| # | Decision | Recommendation |
|---|---|---|
| 1 | EA access | Ask EA for written permission first. Do not schedule collection before an answer. |
| 2 | Manual collection meanwhile | Pause API use pending clarification. Manual screen records remain useful. |
| 3 | Host | Vercel Schedules with Neon, both on free plans, as a trial with an end date |
| 4 | Cadence | Every 30 minutes. The owner chose hourly, then 90 minutes. |
| 5 | Outside monitor | A free service that emails when heartbeats stop. The owner chose none for the trial. |
| 6 | Copies outside the host | Weekly to a computer you control. The owner chose none for the trial. |

Each is separate. On 2026-12-27 the owner approved 3 as a trial, now every 90 minutes, without
waiting for the answer recommended in 1. On 2026-12-28 the owner decided 5 and 6 for the trial: Vercel and
Neon only, for less upkeep. The [risks that come with it](deployment.md#what-the-trial-accepts) are accepted. Both
tools below stay available and neither is a condition for collecting.

## EA access

| Source, read 2026-12-27 | What it means here |
|---|---|
| [User Agreement](https://www.ea.com/legal/user-agreement) section 2, updated 2026-12-17 | EA's websites and online services are covered. Extracting data needs EA's authorization or a legal right. The license is personal and non-commercial. |
| Same, sections 7 and 8 | EA may act against programs gathering information through the game. This does not specifically address the website endpoint. |
| [ea.com robots.txt](https://www.ea.com/robots.txt) | A comment prohibits scraping and data mining without written permission |
| `proclubs.ea.com/robots.txt` | No permission can be inferred from an absent file. |

The website served JSON without a player login in earlier [local checks](phase-1.md).
This shows technical access at that time. Neither a successful response nor the scope of a
robots file on another hostname authorizes automation. Section 2 is the clearest concern.
Owner approval is a separate requirement.

This is a reading by engineers, not legal advice. We found no published permission for the Clubs
endpoints, and no term that names them. Other trackers using them prove nothing about permission.

| Way to collect | Assessment |
|---|---|
| Scheduled requests with EA's written permission | Preferred. Follow any limits EA sets. |
| Scheduled requests without it | Not recommended. The risk falls on the owner's EA account and on continuity. |
| Occasional manual requests | Fewer requests, same terms. Decision 2. |
| Recording and transcribing your own screens | Independent of the endpoints. Slow, and already part of the [evidence procedure](in-game-validation.md). |
| Signing in, imitating a browser, rotating addresses or evading limits | Never |

A request to EA can be this short:

> I run a private, non-commercial history of my own Pro Clubs team's matches. May I read my
> club's results and member totals from the endpoints behind your public Clubs page with
> a fixed User-Agent every 90 minutes? A cycle typically needs 5 to 9 requests and could
> make up to 27 attempts with retries. I would stop on request and follow any limits.

## Hosting

One cycle takes seconds and needs a database session that stays open throughout.

| Collector | Cost | Assessment |
|---|---|---|
| [Vercel Schedules](https://vercel.com/docs/schedules/limits), Hobby | Free | **Recommended trial.** Runs a Python function or our container without a public address. Beta. At most every 15 minutes, up to 15 minutes late, 5,000 runs a month. [No retries](https://vercel.com/docs/schedules/concepts). Runs can repeat, overlap or be skipped. |
| Task Scheduler on the owner's computer | Free | After an outage it can recover only the matches still visible in each window. |
| Small always-on server | Paid | Fallback if the trial proves unreliable. The existing `worker` runs unchanged. |
| [GitHub Actions schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | Free | Not suitable. This repository's logs are public, and runs are delayed or dropped under load. |

| Database | Free plan | Assessment |
|---|---|---|
| [Neon](https://neon.com/docs/introduction/plans) | 1 GB storage, 100 CU-hours and 5 GB public transfer per project per month, up to 6 hours of history (1 GB changes) | Compute or transfer exhaustion blocks even dumps until reset. Full storage blocks writes. |
| [Supabase](https://supabase.com/pricing) | 500 MB, no backups | Good alternative without a compute budget. Pauses after a week without activity. Its generated Data API must be [switched off](https://supabase.com/docs/guides/database/hardening-data-api). Use the session pooler, since direct connections need IPv6. |

**Cadence.** EA shows ten matches per category. Stored matches began 18 to 24 minutes apart, so
ten take about three hours. Quick exits, bursts, stale responses and correlated outages can
exhaust that margin. With five idle minutes after each run the monthly estimate is:

| Cadence | Runs | Neon compute hours of 100 |
|---|---:|---:|
| **90 minutes, used in the trial** | 496 | 11 |
| 60 minutes | 744 | 17 |
| 30 minutes | 1,488 | 34 |
| 15 minutes | 2,976 | 68 |
| Continuous worker, 5 minutes | 8,928 | 186. **Exceeds the plan.** |

These are estimates. Fix the compute size at 0.25 and check actual use after three days. A shorter
cadence separates progression readings between matches better, which helps classification.
At 90 minutes one missed run leaves a gap of three hours, or 195 minutes if the next one also starts
late. That is the whole margin at the busiest pace seen so far. Hourly left room for about two missed
runs. The first missed run therefore already counts as overdue, 115 minutes after the last sync.

The 34 CU-hour case assumes about 5.5 minutes awake per run. App reads, backups,
other branches and autoscaling consume the same project allowance. Measure storage growth
including indexes and revisions, and public traffic including dumps. Weekly copies risk a
week of lost history beyond the short restore window. Prefer daily encrypted off-host copies
if the transfer budget allows. Restore drills must include a new reader and fresh credentials.

Use a [static Schedule](https://vercel.com/docs/schedules), distinct from
[Hobby Cron Jobs](https://vercel.com/docs/schedules/cron-jobs/usage-and-pricing) (daily only).
[Its configuration](deployment.md#the-scheduler) runs a single cycle in the existing image, so
no adapter is needed. Migrate separately, and verify the chosen runtime's limits and quotas.
[Hobby Functions](https://vercel.com/docs/functions/limitations) have a 300-second ceiling.
The request budget cannot bound a streaming response, DB stalls, cold start or shutdown.
Rehearse those and missed or duplicated deliveries using synthetic data before any trial.
Measure actual lateness and the longest gap between consecutive starts.
Alert separately on strict status and quota headroom. A heartbeat proves match sync only.

Use the **direct** Neon address or Supabase's session pooler on port 5432. Known transaction
pooler addresses are rejected. Verify session affinity independently.

### Prepare Neon

The owner chose Neon as the database host on 2026-12-27 and approved
[storing the real archive there](deployment.md#before-private-data) for their own use, then the
trial. Test with synthetic data only.

| File, ignored by Git | Holds | Used for |
|---|---|---|
| `.env` | The local database | Local commands. Do not collect into it during the trial, or point it at Neon. |
| `.env.neon-test` | `TEST_DATABASE_URL` for `clubmetrics_test` on a disposable Neon branch | The test suite |
| `.env.neon` | `DATABASE_URL` for the default branch | Migrations |

Copy each address from the Neon console with connection pooling off. A branch can inherit its
parent's passwords and data. Keep the test branch synthetic and separate its owner password
before storing private data. Restrict file access to the owner and trusted administrators.
Git ignores these files but does not control who can read them.

Check the endpoint and database before each command. Start from a clean shell. Existing environment
variables override `--env-file`, which overrides matching settings in `.env`. Leave
`EA_LIVE_CLUB_ID` unset. Run tests in a checkout without private club settings. Use the test
file only for pytest and the default file only for separately approved migrations.

```sh
uv run --env-file .env.neon-test --extra app pytest
uv run --env-file .env.neon alembic upgrade head
```

Set `PG_BIN` to the directory with PostgreSQL 18's `pg_dump` and `pg_restore` for the full suite.
Check the skip summary. Without the client tools local runs can skip backup tests. Keep the Data API
off and its compute fixed at 0.25. The [reader's password](private-app.md#run-it) is set differently.

## How a scheduled run behaves

`club-metrics collect --unattended --classify` runs one cycle, classifies what it stored and exits.
Set `POLL_INTERVAL_SECONDS` to the schedule's interval, because freshness, backoff and the handling of
repeated deliveries are measured against it.

| Situation | Response |
|---|---|
| `UNATTENDED_UNTIL` unset or past, or `UNATTENDED_CLUB` is not the configured club | Exits 3 without contacting EA. This also applies to `worker`. Use it to end a trial and to stop before EA changes the game edition. |
| EA's name for the club is not `EA_CLUB_NAME` | The run fails after that one request and stores nothing. After a real renaming, change the setting. |
| The stored name is not `EA_CLUB_NAME` and EA does not answer | The same. Only EA's confirmation of the new name lets collection go on. |
| Two runs overlap | One collects, the other exits 0 |
| Delivered twice, one after the other | A run that starts within half the interval of one that already synced the matches exits 0 without contacting EA. After a failed run the wait is five minutes. After an interrupted one there is none. |
| EA refuses or rate limits | The pause applies to this club's collection, including backfill. It starts at the interval and doubles up to an hour, or up to the interval if that is longer. A longer `Retry-After` is kept. Later runs exit 1 without contacting EA. Standalone search is independent. |
| Classification fails | The matches are kept and the run exits 1. The next run classifies them. |
| EA is slow | No request starts after `CYCLE_BUDGET_SECONDS`. The run is partial and the next one continues. |
| Host stops the process | Finished matches are kept. The next run marks the old one interrupted. |
| Host freezes with the lock held | PostgreSQL ends the session after the budget plus two minutes of inactivity. Late writes fail. |
| Database unreachable | Exits 1. The next run starts afresh. |
| The database login can do more or less than [its script](../scripts/collector_role.sql) grants | Exits 1 before contacting EA. A `worker` on the owner's computer is exempt. |

## Knowing when something is wrong

`status` reports the facts. `status --strict` exits 1 if `attention` lists anything.

| Code | Meaning and action |
|---|---|
| `no_recent_sync` | One run was missed: no full match sync for the interval plus 25 minutes, or for three intervals if those are shorter. Look at `last_run`, then the scheduler. |
| `incomplete_run` | The last run was partial, failed or interrupted. Read its errors. |
| `refused_by_ea` | Leave it alone until `waiting_until`. |
| `repeatedly_refused_by_ea` | EA refused the last three runs. Stop and review access. |
| `low_window_overlap` | In the last day a window shared three matches or fewer with the stored history. The next long session could lose some. |
| `classification_behind` | Conclusions about stored matches are missing, or no longer follow from the evidence after a correction, so the application hides them. New evidence has the cycle's limit plus five minutes. Run `classify` and find out why the scheduled one did not. |
| `authorization_ends_soon` | `UNATTENDED_UNTIL` is less than two days away. Collection stops by itself unless the owner decides otherwise. |
| `new_window_gap` | In the last week a window shared nothing with the stored history. Matches are probably lost. |
| `new_league_shortfall` | EA's season counter grew by more than the stored league matches. Compare with the in-game history and record what is missing. |
| `rejected_matches` | Payloads are kept but not readable. They are retried after a parser fix. |
| `stale_snapshots` | An expected snapshot is overdue, including one that never succeeded |

`smallest_window_overlap_last_30_days` shows how close collection came to losing matches. At 3 or
less, investigate timing and seek approval before changing the interval.

The counter check covers league matches in the current season only. It assumes EA's counter settles
within an hour and cannot name the missing match. Playoffs and friendlies rely on window gaps. An
empty list is not proof of a complete history.

### An outside monitor

**Optional. Not used in the trial.** Without one, look at the last sync after playing. If it is more than
two hours old, inspect the runs under **Schedules** at Vercel. A recent sync proves only that matches were read, so
`status --strict` also checks classification and the season totals.

`status` cannot report a scheduler that never starts, so something outside the host has to notice
silence. Any free monitor that alerts when an expected request does not arrive will do. Create one
for each address.
Their addresses are secrets and belong in the scheduler's settings only.

| Setting | Requested after | Alerts when |
|---|---|---|
| `HEARTBEAT_URL` | Every unattended run that synced all match categories | Collection stopped, was refused or fails |
| `JOB_HEARTBEAT_URL` | Every run that was complete and also classified its matches | Matches arrive but part of the job does not |
| `BACKUP_HEARTBEAT_URL` | Every `backup-check` without a problem | A copy is old, damaged or missing, or nobody checks |

For the first two set the period to the interval and the grace to 25 minutes, so that one missed run
alerts. Hosts can start a run late, and the grace covers that. Send alerts to someone who reads them.

Before relying on one, test it with a monitor of its own and no collection. Request its address once,
let it expire, confirm the alert arrived, then request it again and confirm the recovery message.
Record the date. Never test by calling EA or by breaking production.

Each week compare the stored matches with the in-game history. No monitor can see a match that EA
never listed.

## Backup and restore

Use a dedicated database and keep all application tables in its default schema. Only this
schema is dumped. Restore only trusted copies to a clean database with the same default
schema. The checksum detects damage but cannot establish provenance. Use ordinary direct
URLs with credentials and database in the URL and only `sslmode`, `sslrootcert` and
`channel_binding` query parameters. A stale .partial file is incomplete.

Both commands need PostgreSQL's client programs in the server's major version, on the path or in
`PG_BIN`, and refuse any other version.

```sh
uv run club-metrics backup private/backups
```

It writes a dump and a manifest with a checksum, the row count and a fingerprint of every table, all
from one moment, even during collection. `restore` accepts only an empty database, then recomputes
every fingerprint. Test it regularly:

```sh
createdb clubmetrics_restore
RESTORE_DATABASE_URL=postgresql://localhost/clubmetrics_restore \
  uv run club-metrics restore private/backups/clubmetrics-20270101T000000Z.json
```

To recover, restore into a new database, run `alembic upgrade head`, change `DATABASE_URL` and,
only if authorized, start one manual `collect`. Keep the damaged database until `status` looks right.

These files contain player names and are not encrypted. Keep them on an encrypted disk and never in
this repository. Nothing deletes old ones.

### Encrypted copies outside the host

**Optional. Not used in the trial.** Prepared and tested on synthetic data. Setting it up for the real archive
needs the owner's approval of a place, a login and a frequency. The host's own history covers a few hours at most, so
a mistake found the next day can only be undone from a separate copy.

A copy is one [age](https://age-encryption.org) file with the dump and its manifest inside. The
computer that makes copies holds only the public half of the key and cannot read them back.

```sh
uv sync --extra backup
uv run --extra backup club-metrics backup-key FILE      # once, on the owner's own computer
uv run --extra backup club-metrics backup FOLDER --receipts OTHER_FOLDER
uv run --extra backup club-metrics backup-check FOLDER --receipts OTHER_FOLDER
uv run --extra backup club-metrics restore FOLDER/NAME.tar.age --identity FILE --sha256 DIGEST
```

| Rule | Reason |
|---|---|
| Use the [backup login](../scripts/backup_role.sql) | Neither the collector nor the application may read every table. This one may, and it writes nothing. |
| Always give `--receipts` | It asks for an encrypted copy. Without a valid `BACKUP_RECIPIENT` the command then fails and writes nothing. Without `--receipts` and without that setting, `backup` makes a **readable** copy, meant for this computer only. |
| Set `BACKUP_RECIPIENT` | With it, `backup` leaves only an encrypted file. A blank or wrong value is refused. Readable parts exist briefly in a private temporary folder. A killed run can leave them there, so use an encrypted disk. |
| Keep the key file in two places, neither with the copies nor on the host | Without it every copy is lost. With it anyone can read them. |
| Keep receipts apart from the copies | Anyone with the public key can make a file that opens. Only the receipt's digest shows that it is ours. |
| Run `backup-check` on the place the copies end up | It finds a copy that is old, missing, altered or never delivered. It needs no key and no database. Success requests `BACKUP_HEARTBEAT_URL`, so a [monitor](#an-outside-monitor) also notices when the check itself stops. |
| Keep at least two generations, better seven daily and four weekly | Damage may be copied before it is noticed. Nothing here deletes one. |

The frequency is the loss accepted. Daily copies risk about a day of changes, though EA's window of
ten matches in each category can return some. Weekly copies risk a week, most of it for good.

### Recovery drill

Do this before relying on the copies, then every three months and after each migration. Never use the
archive's own database as the target.

1. Fetch a copy and its receipt without using the primary host. Note the time.
2. Restore it into a new empty database with `--identity` and `--sha256`. The command compares every
   table, checks that new rows cannot reuse an ID, and reports the schema version and seconds taken.
3. Run `alembic upgrade head` and `alembic check`.
4. Run the three role scripts and set new passwords. A dump holds no privileges.
5. Start the application against the copy, on `127.0.0.1` and with the **same** `APP_HIDDEN_PLAYERS`,
   `APP_INFORMED_AT` and `APP_HOLD_AFTER`. Confirm that everyone who withdrew is absent and held values are still held.
6. Do not collect from EA. The [drill's test](../backend/tests/test_backup.py) continues collection
   against synthetic responses instead.
7. Record the date, the copy's age, the total time and any problem. Drop the drill's database.

**The database does not contain the settings that hide people.** Keep the current values of
`APP_HIDDEN_PLAYERS`, `APP_INFORMED_AT` and `APP_HOLD_AFTER` with the key, and update them whenever they change. An
archive restored without them would publish someone who withdrew.

## Before activation

The trial already ran for a few hours. To continue it, follow [resuming the trial](deployment.md#resuming-the-trial).
For any other archive:

1. Record decisions 1 to 6 with dates.
2. Tell the squad what is stored and where, and agree how someone can withdraw.
3. Create the database in one region with [three logins](deployment.md#environments): the owner for
   migrations, a collector and a reader. If there is an archive already, copy it in and compare every table.
4. [Deploy](deployment.md#deploy) and set the secrets at the host, with an end in `UNATTENDED_UNTIL`. Turn the
   schedule on with the same end.
5. Confirm that a real match arrives without anyone's computer. If a monitor is used, also stop the
   schedule on purpose and confirm that the alert arrives.
6. At the end compare the archive with the in-game match list, and review lateness, compute use and
   overlap. Then extend, change or stop.

## Tested and untested

On 2026-12-27 a disposable Neon branch with PostgreSQL 18.7 and synthetic data passed checks
for migrations, session locking, expiry and the restricted reader. Two reader tests needed
strong passwords and cleanup without a superuser. The lock test keeps the original worker's
one-second lease and gives the replacement a normal budget.

With 18.7 clients, backup and restore matched all 14 table fingerprints, including Alembic's
version table. Collection continued against synthetic responses after restore. The reader
served all six API routes against a restored copy. A separate read-only check of the default
branch found revision `0003`, no Alembic differences and zero application rows. No private data
transfer or hosted application was tested. CI covers PostgreSQL 16 and 18.

Tested on synthetic data with PostgreSQL 16: refusals across processes, repeated and killed runs,
lock expiry, slow answers, backup during collection, identical restore and continued collection. A
rehearsal ran three days at 30 minutes with late, missing and failing runs. For that one seed it
lost nothing. With a five-hour outage during play, the counter difference equaled the number
lost. The simulated counter was prompt and exact. This cannot establish detection across
resets, counter lag, loss before a settled baseline or other categories. The tests simulate
process interruption and use real PostgreSQL session expiry, without killing a hosted worker.

Untested: a hosted collector, its network path, a scheduler or real alert, waking a suspended
database during collection, the estimates above, and
EA's counter behavior over a full season.
