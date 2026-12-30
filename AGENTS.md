# Working in ClubMetrics

Use this file for repository-wide instructions. Keep local guidance in a nested
`AGENTS.md` only when a subtree needs a different rule. Keep Claude's entry point
as an import of this file. Change a rule at its source.

## Version control

- Start each major phase or independent workstream from current `main` on one scoped
  branch, such as `phase-1/ingestion-and-persistence`. Integrate through a focused PR.
- Use Conventional Commits (`type(scope): summary`, scope optional). Commit coherent
  changes as they become testable and push meaningful milestones. Preserve existing
  work and useful history. Avoid unrelated edits, artificial splits and force pushes.
- Keep the PR concise. Explain the change, key decisions, validation and remaining risks.
  Link the relevant architecture or phase notes.
- Before merging substantial changes, require independent review and passing local
  checks and CI on the proposed revision. Resolve material findings and recheck changes.
  Record the reviewed commit and outcome in the PR.
- Leave the final merge to the owner unless they explicitly delegate it. Verify CI
  on merged `main` before starting dependent work.

## Read only what the task needs

| Task | Start here |
|---|---|
| Run, configure, troubleshoot | [README](README.md), `backend/app/main.py` |
| Verify phase status | [Phase 1](docs/phase-1.md), [Phase 2](docs/phase-2.md), [Phase 2B](docs/phase-2b.md), [Phase 3A](docs/phase-3a.md), [Phase 3B](docs/phase-3b.md), [Phase 3C](docs/phase-3c.md) |
| Check what a statistic means and whether it is usable | [Statistical inventory](docs/data-inventory.md) |
| Change boundaries or plan phases | [Architecture](ARCHITECTURE.md) |
| Decide anything about judging, find open decisions | [Constitution](docs/judging-constitution.md), then the [methodology](docs/judging-methodology.md) |
| Change classification or evidence rules | `backend/app/judging/`, `backend/tests/test_{progression,judging,participation}.py` |
| Change a statistic or its status | `backend/app/judging/{statistics,validation}.py`, `backend/tests/test_validation.py`, and the inventory |
| Change the synthetic judging method | `backend/app/judging/method.py`, `scripts/synthetic_method.py`, `backend/tests/test_method.py`, [Phase 3C](docs/phase-3c.md) |
| Change an earlier simulation or the readiness report | `scripts/*.py`, `backend/tests/test_{scripts,archive_seal}.py`, [Phase 3A](docs/phase-3a.md), [Phase 3B](docs/phase-3b.md) |
| Change an endpoint or field | `backend/app/ea/{client,parsing}.py`, `backend/tests/{factories,test_client,test_parsing}.py` |
| Trace a cycle or a write | `backend/app/ingestion/{collector,store}.py`, `backend/app/db/models.py`, `backend/tests/test_collector.py` |
| Investigate freshness, retries or missing matches | [Operations](docs/operations.md), `backend/app/ingestion/{status,continuity,worker}.py`, `backend/tests/test_{operations,worker}.py` |
| Change the private application | [Application](docs/private-app.md), `backend/app/api/`, `backend/tests/test_api.py`, `frontend/src/` |
| Change hosting, logins, roles or the schedule | [Deployment](docs/deployment.md), `backend/app/api/{access,hosted}.py`, `vercel.json`, `deploy/collector/`, `backend/tests/test_hosted.py` |
| Change how anything looks | `frontend/src/{styles.css,parts.tsx}`, [application design](docs/app-design/README.md), [awards center](docs/awards-center/README.md). Approved look. Check each feature's status before building it. |
| Change backup or restore | `backend/app/db/{backup,offsite}.py`, `backend/tests/test_backup.py` |

## Preserve these boundaries

- Inspect Git status, including untracked work. Keep one Python package, one worker and
  PostgreSQL. Add directories when they have a consumer. Avoid duplicate design or status files.
- Keep private configuration, gamer identities, baselines, captures and dumps out of source
  control. Use synthetic fixtures. Respect refusals and rate limits. Live checks are opt-in.
- Keep raw evidence, nullable values, stable IDs, endpoint scopes and atomic match writes.
  Pair model changes with forward Alembic migrations. Test repeats, partial responses and recovery.
- Bump `RULE_VERSION` when match classification rules change. Label conclusions verified,
  inferred, ambiguous or unavailable. Date new mappings and test on independent captures.
  [Verification criteria](docs/in-game-validation.md#how-much-is-enough) remain proposals.
  Require review before promotion. Never substitute sources or infer personal credit from agreement.
- Keep inferred competition state and judging policy out of ingestion. Leave uncertain facts
  unknown. Record owner decisions only in the [methodology](docs/judging-methodology.md). Its
  [prerequisites](docs/judging-methodology.md#prerequisites-for-scoring) gate any ranking rule.
- Run the relevant checks in [README](README.md). Report skipped checks separately,
  especially PostgreSQL, live EA, container and deployment checks.
