# Private descriptive application

**2026-12-27 · Proposal. Nothing here is approved or built.** An owner-only, local view of the
stored evidence that can be developed while [Phase 3B](phase-3b.md) runs. The
[roadmap](../ARCHITECTURE.md#roadmap-and-decision-boundaries) places the API and dashboard after
judging, so starting earlier needs the [approvals](#approvals-needed) below.

## Purpose and limits

It answers three questions: is collection complete, what happened in a match, and how far can each
number be trusted? It judges nobody.

| Shows | Never shows |
|---|---|
| Collection freshness, gaps, rejected matches and corrections | Scores, rankings, awards or provisional leaders |
| Club match history with result, category and certainty of each classification | Totals, averages, rates or side-by-side player comparisons |
| Our squad's EA statistics per match, with both sources and their status | Sorting by a statistic, "best" marks, or colors for good and bad |
| A player's own appearances in date order | Opposing players' rows, raw payloads or anything outside the club |
| What each statistic means and its limits | A number without its source, state and "attribution unverified" |

## Architecture

```mermaid
flowchart LR
    Collector["Manual collection"] --> DB[("PostgreSQL")]
    DB -- "read-only" --> API["FastAPI, GET only"]
    API -- "same origin, 127.0.0.1" --> UI["React client"]
```

| Part | Choice | Reason |
|---|---|---|
| API | `backend/app/api/` in the existing package, started by `club-metrics app` | One package. Reuses the status, participation, classification and catalogue code, so the client never interprets evidence. |
| Dependencies | FastAPI and Uvicorn as an optional extra | The collector and its image stay unchanged |
| Client | `frontend/` with React, TypeScript and Vite. Types generated from the API schema. | Match history and later award pages need interaction. A changed field fails the build. |
| Delivery | The API serves the built client | One process and one origin. Node is needed only to build. |
| Data | No new table, migration, cache or EA request | Stored evidence stays the only source |

Query one page or match at a time. The `evidence` report reads the full history on every run and is
unsuitable for page requests.

| Endpoint | Returns |
|---|---|
| `/api/coverage` | Freshness, stored matches by category, gaps, rejections. EA's season counter is listed apart, because the periods differ. |
| `/api/matches` | Pages of matches, newest first |
| `/api/matches/{id}` | Classifications, our appearances, both sources per statistic, corrections |
| `/api/players`, `/api/players/{id}` | Names in alphabetical order. One player's appearances by date. |
| `/api/statistics` | The [catalogue](data-inventory.md) with status and limits |

Each statistic is an object, never a bare number. `value` is set only where both sources agree.
States follow the [methodology](judging-methodology.md#evaluation-procedure).

```json
{"name": "goals", "value": null, "state": "disputed", "named": 2, "events": 1, "status": "verified", "attribution": "unverified"}
```

## Protecting the evidence pilot

The pilot requires transcription **before** anyone sees EA's values. An application that shows the
latest match would break that. With a private hold time set, every later match shows only its time,
opponent, score and roster. Its player statistics stay withheld in the API itself until a
transcription for that match is stored or the owner moves the hold. The same hold can cover the
window reserved for the blind trial.

## Privacy and security

- **Local only.** Listen on 127.0.0.1 and refuse any other address. Check the `Host` header, allow no
  cross-origin access and offer no write endpoint. Anything beyond this computer needs a login,
  a security review and separate approval.
- **Read-only database access.** Use a role with read rights only, and mark each connection
  read-only as well.
- **Nothing leaves the computer.** No analytics, external fonts, scripts or images. Display names are
  untrusted text and never rendered as HTML. Keep names out of logs.
- **People can withdraw.** A private setting hides a player by ID everywhere. Opponents appear as club
  name and score only.
- **Synthetic data** for development, tests and any screenshot in a pull request.

## Plan

Each slice is one branch and PR with independent review. Work can stop after any of them.

| Slice | Contents | Done when |
|---|---|---|
| 1. Read API | Coverage, matches, statistics | A write attempt fails, foreign hosts are refused, and response time is measured on a synthetic season |
| 2. Client | Overview and match list, with empty, stale and error states | CI builds and tests the client. Pages work by keyboard and on a narrow screen. |
| 3. Match page | Statistics with both sources, corrections, hold | Tests show that no response reveals a held value and every number carries its labels |
| 4. Player page | Appearances by date, hidden players | Tests show no totals or ordering by performance, and a hidden player appears nowhere |

Evidence work has priority in shared modules. A changed statistic reaches the application through
the catalogue without separate edits. Award pages would later use the same API, after
[release](judging-methodology.md#prerequisites-for-scoring).

## Approvals needed

| Decision | Recommendation |
|---|---|
| Build a descriptive API and client before judging is complete | Approve slices 1–4 for private use only |
| Who may view it | The owner, on the computer that holds the database |
| EA's rating and man of the match | Show on match pages, labelled as EA's opinion and never averaged |
| The squad | Tell members what is shown, and offer withdrawal, before first use |

Not requested: hosting, sharing, logins, new or scheduled collection, opposing players' data,
comparisons or awards.

## Alternatives

| Option | Why not first |
|---|---|
| Static HTML report from the CLI | Cheapest, and enough if only coverage matters. It must be regenerated after every collection and cannot grow into the planned dashboard. |
| Pages rendered by the Python server | No Node toolchain. The interactive dashboard would later need a rebuild. |
| Hosted application | Needs access control, consent for sharing and an operations plan first |
