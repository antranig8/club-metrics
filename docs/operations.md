# Operating collection

**2026-12-27 · Prepared and tested locally. Nothing is scheduled, hosted or activated.**
How collection can run without a person starting it, what remains to be approved, and what to do
when it fails. Provider facts were read on this date and change often.

## Decisions needed

| # | Decision | Recommendation |
|---|---|---|
| 1 | EA access | Ask EA for written permission first. Do not schedule collection before an answer. |
| 2 | Manual collection meanwhile | The same terms apply to it. Pause it, or continue rarely and knowingly at your own risk. |
| 3 | Host | Vercel Schedules with Neon, both on free plans, as a trial with an end date |
| 4 | Cadence | Every 30 minutes |
| 5 | Outside monitor | A free service that emails when heartbeats stop. It receives a request and no data. |
| 6 | Backups | Weekly to a computer you control, with a restore test each month |

Each is separate. Approving a host does not approve collection.

## EA access

| Source, read 2026-12-27 | What it means here |
|---|---|
| [User Agreement](https://www.ea.com/legal/user-agreement) section 2, updated 2026-12-17 | EA's websites and online services are covered. Extracting data needs EA's authorization or a legal right. The license is personal and non-commercial. |
| Same, sections 7 and 8 | Programs that collect information through the game count as unauthorized. EA can suspend or close accounts. |
| [ea.com robots.txt](https://www.ea.com/robots.txt) | A comment prohibits scraping and data mining without written permission |
| `proclubs.ea.com/robots.txt` | Does not exist. That grants nothing. |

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
> club's results from the endpoints behind your public Clubs page, about 5 to 20 requests every
> 30 minutes, identified by a fixed User-Agent? I would stop on request and follow any limits.

## Hosting

One cycle takes seconds and needs a database session that stays open throughout.

| Collector | Cost | Assessment |
|---|---|---|
| [Vercel Schedules](https://vercel.com/docs/schedules/limits), Hobby | Free | **Recommended trial.** Runs a Python function or our container without a public address. Beta. At most every 15 minutes, up to 15 minutes late, 5,000 runs a month. [No retries](https://vercel.com/docs/schedules/concepts). Runs can repeat, overlap or be skipped. |
| Task Scheduler on the owner's computer | Free | Works with the current local database and shares no data. Misses every match played while the computer is off for about three hours or more. |
| Small always-on server | Paid | Fallback if the trial proves unreliable. The existing `worker` runs unchanged. |
| [GitHub Actions schedule](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) | Free | Not suitable. This repository's logs are public, and runs are delayed or dropped under load. |

| Database | Free plan | Assessment |
|---|---|---|
| [Neon](https://neon.com/docs/introduction/plans) | 1 GB, 100 compute hours a month, 6 hours of history | **Recommended.** Plain PostgreSQL with nothing else exposed. Suspends the database for the rest of the month when compute runs out. |
| [Supabase](https://supabase.com/pricing) | 500 MB, no backups | Good alternative without a compute budget. Pauses after a week without activity. Its generated Data API must be [switched off](https://supabase.com/docs/guides/database/hardening-data-api). Use the session pooler, since direct connections need IPv6. |

**Cadence.** EA shows ten matches per category. Stored matches began 18 to 24 minutes apart, so
ten take about three hours. A run every 30 minutes gets four or more chances before anything is
lost. Neon stays awake for five minutes after each run, so at its smallest size a month needs about:

| Cadence | Runs | Neon compute hours of 100 |
|---|---:|---:|
| 30 minutes | 1,488 | 34 |
| 15 minutes | 2,976 | 68 |
| Continuous worker, 5 minutes | 8,928 | 186. **Exceeds the plan.** |

These are estimates. Fix the compute size at 0.25 and check actual use after three days. A shorter
cadence separates progression readings between matches better, which helps classification.

Paid plans are not needed for the trial. Use the **direct** Neon address or Supabase's session
pooler on port 5432. Transaction poolers are refused at startup, because they break the lock.

## How a scheduled run behaves

`club-metrics collect --unattended` runs one cycle and exits. Set `POLL_INTERVAL_SECONDS` to the
schedule's interval, because freshness and backoff are measured against it.

| Situation | Response |
|---|---|
| `UNATTENDED_UNTIL` unset or past | Exits 3 without contacting EA. This also applies to `worker`. Use it to end a trial and to stop before EA changes the game edition. |
| Delivered twice, or two runs overlap | One collects, the other exits 0 |
| EA refuses or rate limits | The pause is stored and applies to every command, doubling to an hour or longer if EA asks. Later runs exit 1 without contacting EA. |
| EA is slow | No request starts after `CYCLE_BUDGET_SECONDS`. The run is partial and the next one continues. |
| Host stops the process | Finished matches are kept. The next run marks the old one interrupted. |
| Host freezes with the lock held | PostgreSQL releases it two minutes after the budget |
| Database unreachable | Exits 1. The next run starts afresh. |

## Knowing when something is wrong

`status` reports the facts. `status --strict` exits 1 if `attention` lists anything.

| Code | Meaning and action |
|---|---|
| `no_recent_sync` | No full match sync for three intervals. Look at `last_run`, then the scheduler. |
| `refused_by_ea` | Leave it alone until `waiting_until`. If it repeats, stop and review access. |
| `new_window_gap` | In the last week a window shared nothing with the stored history. Matches are probably lost. |
| `new_league_shortfall` | EA's season counter grew by more than the stored league matches. Compare with the in-game history and record what is missing. |
| `rejected_matches` | Payloads are kept but not readable. They are retried after a parser fix. |
| `stale_snapshots` | One of the slower endpoints has stopped answering |

`smallest_window_overlap_last_30_days` shows how close collection came to losing matches. At 3 or
less, shorten the interval.

The counter check covers league matches in the current season only. It assumes EA's counter settles
within an hour and cannot name the missing match. Playoffs and friendlies rely on window gaps. An
empty list is not proof of a complete history.

`status` cannot report a scheduler that never starts. Set `HEARTBEAT_URL` to a monitor that expects
a request after each sync and alerts when none arrives. Treat the address as a secret.

## Backup and restore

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

To recover, restore into a new database, run `alembic upgrade head`, change `DATABASE_URL` and start
one manual `collect`. Keep the damaged database until `status` looks right.

Backups contain player names and are not encrypted. Keep them on an encrypted disk and never in this
repository. Nothing deletes old ones.

## Before activation

1. Record decisions 1 to 6 with dates.
2. Tell the squad what is stored and where, and agree how someone can withdraw.
3. Create the database in one region with two roles, an owner for collection and a reader for the
   application. Restore the latest backup into it and compare.
4. Set the secrets at the host. Set `UNATTENDED_UNTIL` two weeks ahead and turn the schedule on.
5. While nobody in the squad uses this computer, confirm that a real match arrives.
6. Stop the schedule on purpose and confirm that the alert arrives. Turn it on again and confirm
   recovery.
7. After two weeks compare the archive with the in-game match list, and review lateness, compute
   use and overlap. Then extend, change or stop.

## Tested and untested

Tested on synthetic data with PostgreSQL 16: refusals across processes, repeated and killed runs,
lock expiry, slow answers, backup during collection, identical restore and continued collection. A
rehearsal ran three days at 30 minutes with late, missing and failing runs. It lost nothing. With a
five-hour outage during play, the counter check reported every lost match.

Untested: any hosted environment, network path, scheduler or real alert, the estimates above, and
EA's counter behavior over a full season.
