# Hosting on Vercel

**2026-12-27 · The owner approved showing the application [publicly](#who-can-open-it), and
[a two-week trial](#the-trial) of scheduled collection. Rankings are not approved.**
Provider facts were read on this date and change often. Neon's preparation, EA access and the
collector's behavior are in [operations](operations.md).

## Environments

Each environment has its own Vercel projects and its own Neon project, so no secret, login, quota or
row is shared.

| | Synthetic | Private |
|---|---|---|
| Application | `club-metrics-synthetic` | `club-metrics` |
| Collector | `club-metrics-synthetic-collector`, schedule disabled | `club-metrics-collector`, [paused](#the-trial) |
| Database | Neon project `club-metrics-synthetic` | Neon project `club-metrics-neon` |
| `EA_GAME_EDITION` | `synthetic` | `fc27` |

The edition is stored with every club. A synthetic deployment pointed at the private database would
find no club, and the reverse holds too. [The script](../scripts/synthetic_archive.py) that writes
invented matches refuses a database that already holds any club.

A Vercel project gives its variables to all of its functions. The collector therefore has a
project of its own, and the application's project never holds a login that can write.

| Database login | Can | Lives in |
|---|---|---|
| Owner | Migrate, create logins | A private file of whoever migrates. Never at Vercel. |
| [`clubmetrics_collector`](../scripts/collector_role.sql) | Read and add records, and correct the columns the script names. Not delete, not change tables, not touch replaced payloads, conclusions or in-game observations. | The collector's project |
| [`clubmetrics_reader`](../scripts/reader_role.sql) | Read the twelve reviewed tables | The application's project |
| [`clubmetrics_backup`](../scripts/backup_role.sql) | Read every table and sequence | Wherever [copies](operations.md#encrypted-copies-outside-the-host) are made. Never at Vercel. |

The collector and the application each check their own login's grants before using it and refuse one
that can do more or less. Observations made in the game share a table with EA's answers, so a trigger
reserves them for the owner: run `baseline` with the owner's login.

A migration can add grants. Deploy a collector only after migrating and running its role script again,
in that order, with the schedule paused.

## Who can open it

**The application is public, the rest is not.** The owner decided this on 2026-12-27 and reports that
the squad agreed. Its project uses Vercel's Standard Protection: the production address is open, while
previews and the address of each single deployment still need Vercel's login. The collectors, the
synthetic site and both databases stay closed. Visitors see gamertags, EA player IDs, and who played in
which match and when. Holds, withdrawals and the field list apply to them too. Search engines are asked
to stay away. To close it again, set protection to All Deployments and `APP_LOGIN=vercel`, then deploy.

### When someone withdraws

1. If it is urgent, close the site first: set protection to All Deployments. That takes effect at once.
2. Add them to `APP_HIDDEN_PLAYERS` as [described](private-app.md#withdrawal-and-notice) and deploy.
   A deployment also drops the kept answers, which name nobody.
3. Signed out, in a private window, open their profile's old address on every address of the project.
   It must answer 404. Look for every name they used in `/api/squad`, `/api/players` and the pages of
   their matches.
4. Open the site again. Never roll back to, or promote, a deployment from before the change, because
   it has the old settings. Delete those deployments.
5. Copy the new value to where the [recovery settings](operations.md#recovery-drill) are kept.

Pages that people have open, saved or copied cannot be recalled.

**Vercel Authentication on all deployments** covers every address, including production, previews
and old deployments. [Free on every plan](https://vercel.com/changelog/protect-production-deployments-for-free-on-every-plan)
since December 2026. On the free plan it admits the owner and
[one more person](https://vercel.com/docs/deployment-protection/methods-to-protect-deployments/vercel-authentication#access-requests).

`APP_LOGIN` decides whether the application adds a login of its own.

| `APP_LOGIN` | Meaning |
|---|---|
| `public` | **Used now by the private archive's application.** No login. Vercel keeps the overview, the match list and the statistics for up to five minutes. Pages that name people are never kept. |
| `vercel` | No second login. Whoever passes Vercel sees everything. |
| `key` (default) | One key per person, made by `club-metrics key NAME --role owner`. Use it before anyone else gets access. |

With `vercel` that login is the only lock. The application cannot tell whether it is on. These open
the archive to others: turning protection off, a shareable link, a protection exception, or an
[automation bypass secret](https://vercel.com/docs/deployment-protection/methods-to-bypass-deployment-protection/protection-bypass-automation).
**`vercel curl` creates such a secret without asking.** Never use it on the private project.

With `key` the configuration holds only each key's digest. A session lasts 12 hours in a cookie that
scripts and other sites cannot use.

| Role | Sees |
|---|---|
| `owner` | Everything the application shows |
| visitor | The same, on a `public` site only. A separate role, so that anything added for the owner alone stays closed to visitors. |
| `member` | Overview, match list, statistics catalogue. No individual player, and no single match, because it lists them. |

The member role is a cautious default, not a decision about the squad. The rule is in one place,
[`create_app`](../backend/app/api/server.py). Holds, withdrawals and the field list apply to everyone.

To remove someone, or replace a lost key, edit `APP_PEOPLE` and deploy again. Their sessions end with
the new deployment. **Old deployments keep the old list**, so delete them too. Use plain names, not gamertags.

The application refuses to start if a setting is missing or unsafe, and serves nothing if its database
login can do more than read. The local command `club-metrics app` is unchanged and has no login.

## Settings

| Variable | Project | Value |
|---|---|---|
| `APP_DATABASE_URL` | Application | The reader's direct address with `sslmode=require&channel_binding=require` |
| `APP_LOGIN` | Application | `public`, `vercel` or `key`, as [above](#who-can-open-it) |
| `APP_PEOPLE` | Application, with `key` | `name:role:digest` for each person, separated by spaces |
| `APP_SESSION_SECRET` | Application, with `key` | At least 32 random characters. Changing it signs everyone out. |
| `EA_CLUB_ID`, `EA_GAME_EDITION`, `POLL_INTERVAL_SECONDS` | Both | The same in both |
| `APP_PRIVATE_APPROVED` | Private application only | The date hosting was approved. Without it only synthetic data is served. |
| `APP_HOLD_AFTER`, `APP_HIDDEN_PLAYERS`, `APP_INFORMED_AT`, `APP_SHOW_EA_RATING`, `APP_SQUAD_LAST`, `APP_SHIRT_NUMBERS` | Application | As in [the application's settings](private-app.md#run-it). A public site refuses to start on real data unless `APP_INFORMED_AT` is set and `APP_HIDDEN_PLAYERS` names someone or is the word `none`. Blank or only commas is refused. |
| `DATABASE_URL` | Collector | The collector's direct address |
| `UNATTENDED_UNTIL`, `UNATTENDED_CLUB` | Collector | The approved end of [the trial](#the-trial), and the approved club as `edition/platform/ID`. Without both there is no collection. |
| `EA_CLUB_NAME` | Collector | The club's name at EA. A run stops at any other name before it reads or stores a match. |
| `HEARTBEAT_URL`, `JOB_HEARTBEAT_URL` | Collector | Optional [monitor addresses](operations.md#an-outside-monitor). Unset in the trial. |

Store each as a Secret for the Production environment only. Previews then have no settings and refuse
to start.

## Deploy

Install the CLI, run `vercel login`, and create both projects on the free Hobby plan. Before the first
deployment, open each project's **Deployment Protection** and set Vercel Authentication to **All Deployments**.
Set the collector project's root directory to `deploy/collector` and allow files outside it.

1. As the owner, migrate, run the role scripts, and set their passwords
   [as described for Neon](private-app.md#run-it).
2. For synthetic data only, fill the database with the collector's login:
   `uv run python scripts/synthetic_archive.py`.
3. Add the settings with `vercel env add NAME production`, which reads the value without showing it.
4. From a clean checkout of `main`, after its review, merge and passing checks, run `vercel deploy --prod`
   for each project. Choose the project with
   `vercel link`, or with `VERCEL_ORG_ID` and `VERCEL_PROJECT_ID`.
5. Run the [checks](#checks-after-each-deployment).

[`.vercelignore`](../.vercelignore) lists the only files that may be uploaded. Pushing to Git deploys nothing, even
if the repository is connected later.

[`vercel.json`](../vercel.json) divides the application's project into two
[services](https://vercel.com/docs/services), a beta that every plan includes. `/api` goes to the backend and
everything else to the frontend.

| Service | Contents |
|---|---|
| `frontend` | The React client as static files, with the same security headers as the API |
| `backend` | The FastAPI application, next to the database in `iad1` |

They stay in one project because they share one address. With two, the login, the cookie and the
same-origin rule would each need an exception.

## The scheduler

[`deploy/collector`](../deploy/collector/vercel.json) runs the existing image every 90 minutes. One cron
line cannot say that, so two schedules, `collect` and `collect-between`, take turns. Each calls
`club-metrics collect --unattended --classify`, because a match has no category until it is
classified. It has no public address and needs no adapter.

Set its [settings](#settings) before deploying.

**Deploying to production activates a schedule it has not seen before**, in the synthetic collector's
project too. Without `UNATTENDED_UNTIL` each run exits 3 and never contacts EA. Disable every schedule
that should not run, by name: `vercel schedules disable collect` and
`vercel schedules disable collect-between`. That choice survives later deployments. Renaming a
schedule or rolling back past it creates a new, active one, so check `vercel schedules list` after
each deployment.

### The trial

| | |
|---|---|
| Approved | 2026-12-27, by the owner, for the intended club only |
| Cadence | Every 90 minutes, by the owner's choice. Hourly for the first runs. `POLL_INTERVAL_SECONDS=5400` in both projects, and `AGGREGATE_INTERVAL_SECONDS=2400` in the collector, so that a run after a late one still reads the season totals. |
| Ends | 2027-01-11 02:00 UTC. Later runs exit 3 without contacting EA. |
| First run | 2026-12-28 02:44 UTC, from Vercel. Every request succeeded and four matches were added. |
| Main archive | Neon, from that run on. Do not also collect into the local database. |
| Paused | Both schedules since 2026-12-28 07:28 UTC, by the owner's decision. Resuming needs a new one. |
| Stop early | `vercel schedules disable collect` and `vercel schedules disable collect-between` in the collector's project |
| Unresolved | [EA access](operations.md#ea-access) |

Extending it needs a new decision. Review lateness, overlap and compute use first.

### What the trial accepts

The owner decided on 2026-12-28 to use what Vercel and Neon offer and nothing else.

- **Nobody is told when collection stops.** It is noticed when someone [looks](operations.md#an-outside-monitor). Matches
  that leave EA's window of ten per category before then are lost.
- **Neon is the only copy.** Its free plan has up to six hours of history, limited to 1 GB of changes, and
  one manual snapshot, all in the same project. The snapshot grows old, and replacing it leaves a moment without one.
- The site and the collector share one project's limits, so one can exhaust them for both.

### Resuming the trial

**Needs the owner's approval, and before it an independent review of merged `main` with passing checks.** Stop at
the first surprise and leave both schedules off.

1. Set the application's project to **All Deployments** while it still runs an older revision. Signed out, check
   every production name, old deployments and `/api` addresses.
2. Confirm that both schedules are inactive, no run is open, and the database is at revision 0003.
3. In Neon take a manual snapshot without an expiry. Restore it with **Multi-step restore**, which makes a new
   branch and leaves production alone. Never choose **One-step restore** or **Migrate connections and settings**.
4. On that branch, as the owner, compare row count and content hash of all 13 tables before and after
   `alembic upgrade head` and `scripts/collector_role.sql`, the latter with `ON_ERROR_STOP` in one transaction. Check
   the trigger, both restricted logins and `alembic current`. Then do the same on production and delete the
   branch. No collector may ever point at it.
5. Check the collector's [settings](#settings): `UNATTENDED_CLUB` against the club itself, `EA_CLUB_NAME` not blank, the
   intervals 5400 and 2400, and `UNATTENDED_UNTIL=2027-01-11T02:00:00Z`.
6. Deploy the reviewed `main` to the collector's project. Confirm that both schedules are inactive, and again
   a few minutes later. Never turn on or roll back to an older collector.
7. Turn both on with the trial's own end, which Vercel then enforces as well. The option needs a current CLI,
   and Vercel does not say whether an end survives a deployment, so check it after each one:
   `vercel schedules enable collect --until 2027-01-11T02:00:00Z`, and the same for `collect-between`.
8. Start nothing by hand. Check the first ordinary run: right club, complete, classified, nothing
   rejected or refused, and in each category an overlap with stored matches. No new match can be right.
   Once the totals had time to arrive, run `status --strict`.

The site reopens later and separately. Deploy the same `main` to the application while it is closed. Through the
login check withdrawals, by ID and every name, on the roster, players, matches and direct profile addresses, then
the notice time, holds, shirt numbers, every production name, cache headers, and a tab opened before the deployment.
Check signed out that everything is closed. After the owner approves, reopen and check signed out again.

Vercel does not retry a failed run, can deliver one twice, and on the free plan starts it up to 15 minutes
late. The [collector's own rules](operations.md#how-a-scheduled-run-behaves) cover each case.

## Addresses

Give people one address only, the project's production domain. The application answers to that name and to
the deployment's own, and refuses any other with 400, so nobody can point a different name at it.

Vercel also gives a project further production names, which `vercel inspect` lists. There the page's
frame loads while its data is refused. Remove such a name in the project's **Domains**, or redirect
it to the main one. Do not add it to the accepted names.

## Checks after each deployment

| Check | Expected |
|---|---|
| The names that `vercel inspect` lists | One address in use. Every other is removed, redirects or refuses. |
| Open `/`, `/api/overview` and `/api/session` on every address, signed out of Vercel | Redirect to Vercel's login, except the public production address |
| Signed in to Vercel, `APP_LOGIN=vercel` | The overview at once. `/api/session` answers `"login":false`. |
| Signed in to Vercel, `APP_LOGIN=key`, without a key | Sign-in page. `/api/overview` answers 401. |
| Member key | No Players page. `/api/players` answers 403. |
| Synthetic project | The synthetic banner. Never on the private one. |
| Project settings, Deployment Protection | Standard Protection for the public application, otherwise All Deployments. No bypass secret, exception or shareable link. |
| `vercel schedules get collect`, and the same for `collect-between` | `inactive` for synthetic, `active` for private only while the owner has approved collection |
| `vercel env ls` in each project | No owner login. `UNATTENDED_UNTIL` only in the private collector. |

## Before private data

Done on 2026-12-27, before the site was public:

- The test branch in Neon has its own owner password. Branches copy their parent's.
- The local archive was copied in one transaction, with every table compared before the commit.
- The application uses the restricted reader. The owner's login is not at Vercel.
- EA's rating and man of the match are hidden until
  [decision 4](private-app.md#decisions-needed) is made. The hold and withdrawals apply as before.

Still open:

| Open | Needed for |
|---|---|
| Tell anyone who joins the squad what is stored and shown, and offer withdrawal | Before their first stored match |
| How long to keep records | Longer use |
| [EA access](operations.md) and a new decision | Scheduled collection after the trial |

Player statistics of new matches stay [held](private-app.md#protecting-people-and-the-pilot) until
that player's in-game screen is recorded. Scores, results and categories show at once.
