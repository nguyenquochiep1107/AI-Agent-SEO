# Phase 02 Report — Core campaign engine and v4 Skill workstream

Date: `2026-12-10`  
Master roadmap: `SOCIAL_BACKLINK_ENTITY_ROADMAP_v4_API_ONLY_SKILL_DRIVEN.md` v4.0  
Owner approval: migration plan and Phase 2 approved `2026-12-10`  
Gate: **PASS — local core and Skill contract only; live execution remains disabled**

## 1. Before-phase contract

### Objective

Implement the deterministic local campaign core and the v4 Skill workstream for
S03, S04, S05 and S14 without adding a publish route or bypassing core guards.

### In scope

- Deterministic planning and stable instance IDs.
- SQLite quota table/migration and atomic reservations.
- Target registry and bounded SSRF-aware verifier with injectable transport.
- Angle planning, duplicate detection, state transition and redacted audit.
- Offline CLI: `plan`, `verify-targets`, `show-status`, `audit`.
- v4 Skill registry validation, bundle contract and eight current Skill specs;
  Phase 2 bundles are S03, S04, S05 and S14.

### Out of scope

- OAuth/token creation or account verification.
- Platform HTTP adapters, remote content writes, drafts, schedules or publish.
- Content templates/media production/approval/publishing Skills owned by later
  phases.

### Permitted side effects

Local project files, temporary test SQLite/workbook fixtures and local test
output only. No live API call was executed; all target HTTP behavior was tested
with fake transport.

## 2. Completed roadmap tasks

| Task | Result | Evidence |
|---|---|---|
| P2.01 | Deterministic planner with stable IDs, dates/timezone conversion and rerun stability. | `core/campaign_planner.py`, `core/idempotency.py` |
| P2.02 | SQLite v2 quota table, atomic reservation, idempotent claim, release/consume and concurrent-worker guard. | `core/database.py`, `core/quota_manager.py`, `tests/test_phase2_core.py` |
| P2.03 | Owner-domain target registry, HTTPS/credential/domain normalization and no implicit target creation. | `core/target_registry.py` |
| P2.04 | Bounded verifier with redirect limit/loop, private-IP SSRF block, soft 404, HTTP error and noindex separation. | `core/target_verifier.py`, fake transport tests |
| P2.05 | Deterministic platform-fit angle planner with utility independent of links. | `core/angle_planner.py` |
| P2.06 | Exact hash block, near-duplicate review and URL/brand-only distinction. | `core/duplicate_checker.py` |
| P2.07 | Stable instance/idempotency keys and one active reservation/claim invariant. | `core/idempotency.py`, `core/quota_manager.py` |
| P2.08 | Illegal transition guard and append-only redacted audit logger. | `core/state_machine.py`, `core/audit_logger.py` |
| P2.09 | Offline CLI implemented; help exposes only four commands and no publish route. | `scripts/social_backlink.py`, CLI fixture run |
| P2.10 | Skill registry/loader validation plus S03/S04/S05/S14 specs, evals and runtime trace fields. | `core/skill_registry.py`, `.agents/skills/`, `tests/skill_evals/` |

## 3. v4 Skill evidence

Eight canonical Skill bundles now exist: S01, S02, S03, S04, S05, S14, S16 and
S23. S03/S04/S05/S14 outputs carry Skill ID/version, input hash or payload
hash and guard references in their runtime result objects. The registry has 23
unique records, an acyclic dependency graph and current statuses:

- `SPEC_READY`: 12
- `PLANNED`: 10
- `BLOCKED`: 1 — S11 BAND pending group/permission/public-visibility evidence
- `IMPLEMENTED`: 0
- `TESTED`: 0 as a registry status; the static/eval suite itself has real test
  evidence, but no Skill is promoted to `TESTED` until the full phase/runtime
  evaluation contract is complete.

`core/skill_registry.py` validates IDs, slugs, phases, platform scopes,
side-effect classes, dependencies and cycles. It does not install system-wide
Skills or grant permissions. Python/SQLite/orchestrator guards remain primary.

## 4. Files added or changed

### Core and CLI

- `core/campaign_planner.py`
- `core/quota_manager.py`
- `core/target_registry.py`
- `core/target_verifier.py`
- `core/angle_planner.py`
- `core/duplicate_checker.py`
- `core/idempotency.py`
- `core/state_machine.py`
- `core/audit_logger.py`
- `core/skill_registry.py`
- `core/database.py` — schema migration v2 adds `quotas`
- `scripts/social_backlink.py`, `scripts/__init__.py`

### Skills and evals

- `.agents/skills/{social-backlink-entity,brand-entity-knowledge,platform-policy,universal-audit}/SKILL.md`
- `.agents/skills/{campaign-planning,target-url-verification,content-angle-planning,duplicate-detection}/SKILL.md`
- `Skills/skill_registry.yaml`, `Skills/README.md`
- `docs/architecture/skill_contract.md`
- `tests/skill_evals/{__init__.py,test_registry.py}`
- `tests/test_phase2_core.py`
- `tests/fixtures/plan_input.json`

### Context documents

- `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md`
- This report: `docs/phase_reports/phase_02.md`

## 5. Commands and tests actually run

Executed with the existing Python 3.15.2 reference virtual environment because
the project venv/dependency installation remains deferred:

```text
python -m unittest discover -s tests -p test_*.py -v
Ran 24 tests in 0.150s
OK
```

Also executed successfully:

- `python -m compileall -q core platforms scripts tests`.
- `python scripts/social_backlink.py --help` — showed only `plan`,
  `verify-targets`, `show-status`, `audit`; no `publish` command.
- `python scripts/social_backlink.py plan --input tests/fixtures/plan_input.json`
  — emitted one deterministic local Pinterest instance with no network call.
- Registry static audit — 23 IDs, 23 unique IDs, statuses 12/10/1, no invalid
  platform scope or dependency cycle.
- Reference key hash audit — unchanged from Phase 0.
- Artifact audit — no `.pyc`, SQLite, workbook or log artifact retained after
  cleanup.

Not run by design:

- No live target URL GET; verifier tests use fake transport and injected DNS.
- No OAuth/token flow, platform adapter, publisher, scheduler or remote write.
- No `pytest` command because it is not installed in the available environment;
  the 24 tests were run through `unittest` and are reported exactly as run.

## 6. Acceptance checklist

- [x] Plan rerun is deterministic and does not create new instance IDs.
- [x] Two concurrent workers resolve to one reservation/claim.
- [x] Quota cap is enforced and idempotent reservation is preserved.
- [x] Invalid target, domain, URL and placement fields block locally.
- [x] Exact duplicate blocks; near duplicate reviews; URL/brand-only overlap is
  not automatically duplicate.
- [x] Illegal workflow transition is rejected.
- [x] Audit metadata redacts secret-like values.
- [x] CLI is offline/read-only and has no publish route.
- [x] Skill registry has all 23 IDs and no dependency cycle.
- [x] Phase 2 Skill bundles have required front matter, sections and evals.
- [x] Skill trace includes ID/version/input or payload hash and guard refs.
- [x] No live adapter write exists.

## 7. Limitations and blockers

1. Project-scoped Codex Skill discovery is still `NEEDS_REVIEW`; the repository
   bundle path is not claimed to be automatically discovered by the client.
2. S11 BAND remains blocked until owner/community rules, membership, write
   permission and public/private visibility evidence are approved.
3. All six platform accounts remain disabled with quota zero. Phase 4 is still
   required for authorized read-only capability verification.
4. Python 3.12/Pydantic/HTTPX/PyYAML/pytest are declared but not installed in
   the new project environment. The current foundation uses standard-library
   models, SQLite and JSON-compatible YAML fixtures.

## 8. Integrity and side-effect counts

- Reference files modified: **0**.
- Reference side-effecting scripts executed: **0**.
- Live API reads with credentials: **0**.
- Remote writes/publishes/schedules/media uploads: **0**.
- Credentials/tokens created or stored: **0**.

## 9. Exit decision

Phase 2 is complete within its approved local/offline boundary. The project is
stopped at the **Phase 3 — Content and QA engine** approval gate. Phase 3 will
create S06–S16 content/media/QA/policy work only after explicit owner approval;
it will not enable live platform execution.
