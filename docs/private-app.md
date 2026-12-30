# Descriptive application

**2026-12-27 · First version built and tested on synthetic data.** It shows the stored evidence to
people and judges nobody. The owner approved [showing it publicly](deployment.md#who-can-open-it) on
2026-12-27 and reports that the squad agreed. Rankings are not approved.

| Shows | Never shows |
|---|---|
| What the Ballon d'Or is, its approved principles, why there are no standings yet, the approved board with every place empty, and EA's current member list on equal plates, without anything they did | An order of merit, a contender or a hint of either |
| Freshness, gaps, league matches EA counted and we lack, rejected matches | Scores, rankings, awards or provisional leaders |
| Match history with the certainty of each classification, and corrections | Totals, averages or rates of a player's statistics, or side-by-side comparisons |
| Both EA sources for each statistic of our players, per match | Sorting by a statistic, "best" marks, colors for good and bad |
| A player's appearances by date, positions, recorded time, kinds of evidence | Opposing players, raw payloads |
| EA's rating and man of the match, labelled as EA's opinion. Off for real data until [decision 4](#decisions-needed). | A number without its state |

**Added since the proposal.** Club results per category, positions played, recorded time and counts of
evidence states. They describe the archive and opportunity. None measures how well someone played.

## Run it

Use a dedicated local PostgreSQL 16 database with the current migrations in `public`.
As the table owner with role creation rights, run the following once. Set `PGHOST`,
`PGPORT`, `PGUSER` and `PGDATABASE` for the intended local database and use the password
prompt. Keep credentials out of command arguments. psql does not read the project's
`.env`. The login is cluster-wide. For a new database in the same cluster, review the
existing role and apply only the grants there.

```sh
psql -X -v ON_ERROR_STOP=1 -1 -f scripts/reader_role.sql
psql -X -c '\password clubmetrics_reader'
```

For an approved Neon database, follow [Neon's restricted role procedure](https://neon.com/docs/manage/roles#create-a-restricted-role-without-exposing-its-password).
Neon rejects the hash from `\password` and can retain SQL passwords in `pg_stat_statements`.
Keep the final password out of SQL. Roles created through the console get administrative access.

1. Connect as the owner over direct TLS from an external psql session with history disabled.
   Check the endpoint, branch and database first. For a fresh role, run the following from
   the repository root in one transaction. Only the twelve reviewed tables receive grants.

   ```sql
   \set ON_ERROR_STOP on
   BEGIN;
   \i scripts/reader_role.sql
   ALTER ROLE clubmetrics_reader NOLOGIN;
   DO $$ BEGIN
     EXECUTE format('ALTER ROLE clubmetrics_reader PASSWORD %L', 'Aa1-' || gen_random_uuid());
   END $$;
   COMMIT;
   ```

2. Reset that existing role's throwaway password in the Neon console on the same branch.
   Store the generated credential only in the app's private server-side configuration.
3. As the creating owner, run `ALTER ROLE clubmetrics_reader LOGIN;` after the reset.
   Verify the startup check and denied writes. Repeat the grants check after restoring a dump,
   which omits privileges. Never supply the owner URL to the app.

Set `APP_DATABASE_URL` to the reader URL in an app-only environment. Keep the collector's
`.env` and both owner files out of that checkout. Use the same club, platform, edition and
poll interval as the collector. For a private trial, build and run from the app checkout root.

```sh
uv sync --extra app
cd frontend && npm ci && npm run build && cd ..
uv run --extra app club-metrics app
```

Open `http://127.0.0.1:8000`. For synthetic development only, run `npm run dev` from
`frontend/` as well and use the address it prints. Use the built client for a private trial.

| Setting | Meaning |
|---|---|
| `APP_DATABASE_URL` | Required. Use the dedicated role in [reader_role.sql](../scripts/reader_role.sql). |
| `APP_HOLD_AFTER` | Hide player statistics from this instant inclusive. Can start earlier than the [catalogue](data-inventory.md) declaration, never later. |
| `APP_HIDDEN_PLAYERS` | People who appear nowhere, separated by commas: an EA player ID, or any gamertag they use or used. See [withdrawal](#withdrawal-and-notice). |
| `APP_INFORMED_AT` | Everyone in the club until this moment has been told about the archive. Whoever appears later is hidden until it is moved forward. Unset hides nobody. See [notice](#withdrawal-and-notice). |
| `APP_SHIRT_NUMBERS` | `ID:number` or `gamertag:number` for each known shirt, separated by commas. EA does not supply numbers, so other shirts stay blank. Prefer the EA player ID, which is the end of the address of their page. A gamertag gives no number while it could mean two people, after it [returned](#withdrawal-and-notice), or before their first stored match. |
| `APP_SQUAD_LAST` | Gamertags, separated by commas, that end the squad on the Ballon d'Or page, in this order. Everyone else is alphabetical, and the page says that some were placed last. Never use it to express merit. |
| `APP_SHOW_EA_RATING` | `true` once decision 4 approves EA's rating and man of the match. Synthetic data always shows them. |

## Design

```mermaid
flowchart LR
    Collector --> DB[("PostgreSQL")]
    DB -- "read-only role" --> API["FastAPI, GET only"]
    API -- "same origin, 127.0.0.1" --> UI["React client"]
```

- **One package.** `backend/app/api/` reuses the status, classification, participation and catalogue
  code. FastAPI and Uvicorn are an optional extra, so the collector and its image are unchanged.
- **The server decides.** [Schemas](../backend/app/api/schemas.py) list every field that may leave it.
  The client only displays, and its types are generated from them.
- **Live conclusions.** Classifications are rechecked on each request and withheld when outdated. No
  cache, table or migration was added.
- **One value or two.** `value` is set only where both sources agree. Otherwise both are shown. Every
  statistic says that attribution is unverified.

On a synthetic season of 397 stored matches the overview took 0.5 seconds and other pages 0.15 or
less. Page the overview's evidence count by period if real archives make it slow.

## Protecting people and the pilot

- **Hold.** At and after the cutoff the server sends only the player ID and name for a held
  appearance. A roster-matched screen with at least one catalogued count releases the whole
  row. Finish all planned blind transcription before importing any part of that player's
  screen. A withdrawal restores the hold. The app cannot prove blindness or completeness.
  Team scores, stored appearance dates and held counts remain visible. A time-based headcount
  is hidden if anyone is held or withdrawn. Missing time stays unknown. `validate` and direct
  database access are outside this protection.
- **Local by default.** `club-metrics app` has a fixed address. The `Host` header is checked, no
  other origin gets access and no route writes to the database. Hosting adds
  [Vercel's login, one of its own, or neither once the owner makes it public](deployment.md#who-can-open-it).
- **Two read-only layers.** Startup checks the login, membership, grants and ownership in the
  default schema. Connections default to read-only. New tables need explicit review. A database
  login can still read private raw fields in allowed tables, including other clubs in them.
  Keep credentials private and separate. Recheck after migrations, restores or role changes.
- **The page loads only its own files.** Locally nothing leaves the computer and requests are not
  logged. Hosted, Neon holds the data and Vercel logs requested addresses, which contain player IDs.
- **Locally there is no login.** Other accounts and programs on this computer may reach the server.
  Use a trusted single-user computer and stop the app when finished.

### Withdrawal and notice

[One rule](../backend/app/api/identity.py) decides who may be shown, and every page, link and count
uses it.

- **By ID or by name.** An entry of `APP_HIDDEN_PLAYERS` hides whoever has that ID and whoever is or
  was called that, including their other names. Case, width and spacing do not matter. A name works
  before someone's first match and keeps working after it. Prefer the ID once there is one, and leave
  the name in place.
- **When unsure, less is shown.** A name on EA's member list stays off if anyone hidden ever used it,
  even if someone else uses it too. Two people with one name get no link, because the list has no IDs.
- **A returning name is nobody yet.** If a name leaves the list and returns, or two members shared it
  and one is left, the list cannot tell who that is. The squad then links it to nobody, and the
  earlier player's page says that their membership is unknown. Their next match under the name
  settles it. A new notice does not. The page and its matches stay available by ID. A list that was
  seen again after a match counts as seen then, even if nothing on it changed.
- **Membership follows the link.** Pages say "in the club" for exactly the people whom the squad links
  to. If a name is missing from a list last seen before that person's latest match, it is unknown.
- **Notice first.** With `APP_INFORMED_AT`, someone who joins later is counted as "not shown" until
  the owner has told them and moved the time forward. A new gamertag of someone without a match
  counts as a new person.
- **What proves notice.** Playing before that moment, or a first match under a name that was on the
  list then and has meant one member ever since. A name taken later proves nothing. If two members
  share a name at the notice or afterwards, that name is withheld until the time is moved. So is one
  that leaves the list and returns, unless a match since then shows who it is. Two members who still share it then stay off the squad, and each is
  shown by ID once they have played.
- **An old name is not freed by a departure.** Once a list since the notice has a name next to a later
  name of whoever last played under it, that entry is somebody else. It stays off the squad after
  either name leaves the list, until a match shows who it is or the time is moved to a list with only
  one of them. If several people played under it last, one of them listed elsewhere is enough, even
  if another has not played since.
- **Limits.** If a gamertag changes hands between two collections, nothing in EA's data shows it.
  Someone who withdrew by name and was renamed before their first match can only be caught by
  `APP_INFORMED_AT`. Original rows, backups, browser history, copies and other people's
  recollection remain.

To withdraw someone: add the entry, restart or deploy, and check as a visitor that their profile
answers 404 and that their names are absent from the squad, the player list and their matches. The
server logs how many entries match nobody. Expect that for someone without a match. Otherwise look for
a typing error. On a public site, follow [these steps](deployment.md#when-someone-withdraws).

## Next slices

| Slice | Contents | Waits for |
|---|---|---|
| 1. Real data, locally | Reader role on the private database, squad informed, one session of use | Decisions 1 and 2 |
| 2. Reading aids | Date filter, progression over the season, export for the owner | Feedback from slice 1 |
| 3. Player totals | Sums with the share of appearances they rest on | Decision 3 |
| 4. Hosting | [Built](deployment.md), and [public](deployment.md#who-can-open-it) since 2026-12-27 | [What remains](deployment.md#before-private-data) |

Award pages could later use the same server, after
[release](judging-methodology.md#prerequisites-for-scoring).

## Decisions needed

| # | Decision | Recommendation |
|---|---|---|
| 1 | Use on the real archive, by the owner | **Approved 2026-12-27**, first behind Vercel's login and later that day publicly |
| 2 | The squad | The owner reports that the squad agreed. Tell whoever joins and offer withdrawal, then move `APP_INFORMED_AT`. |
| 3 | Totals per player, such as goals over a season | Not yet. Disputed counts affect some players far more than others, so sums would look like a ranking and favor whoever collects surplus. |
| 4 | EA's rating and man of the match on match and player pages | Keep, labelled, never averaged |
