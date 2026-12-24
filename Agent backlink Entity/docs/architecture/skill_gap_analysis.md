# V4 Skill Gap Analysis and Migration Plan

Date: `2026-12-10`  
Master roadmap: `SOCIAL_BACKLINK_ENTITY_ROADMAP_v4_API_ONLY_SKILL_DRIVEN.md`  
Roadmap version: `v4.0`  
Roadmap SHA-256: `A92525AB987F18B55F9B0882EAD93B68647A25C2CD08AA2A178F7221752B5811`  
Project state at audit: v3 Phase 0 and Phase 1 accepted; Phase 2 not approved.  
Decision: **migration analysis complete; no phase restarted and no live action**

> The hash above is a roadmap identity recorded from the full read. The complete
> value is also recorded in `AGENTS.md` and `DECISION_LOG.md`; any future v4
> change requires a complete re-read and owner review.

## 1. Executive conclusion

The project is not new. It has a working Phase 1 foundation from v3: SQLite
schema/migration, domain models, deny-by-default configuration, six-platform
contract registry, state/workbook/security design and 11 offline tests. It does
not have the v4 Skill layer.

The smallest safe migration is additive:

1. Replace the master-roadmap reference with v4 and preserve v3 Phase 0/1
   reports as historical evidence.
2. Add one versioned registry containing S01–S23 with honest statuses.
3. Add the Skill contract/loader/eval workstream before Phase 2; do not create
   23 empty `SKILL.md` files.
4. Add each Skill bundle and its evals only in the phase that owns it.
5. Keep runtime guards in Python/SQLite/orchestrator. Skills select and explain
   procedures; they never grant permission or replace quota, approval,
   idempotency, policy, rate, budget or readback enforcement.
6. Treat actual API/account verification for all six platforms as a later
   Phase 4 gate. The v4 request for six-entity coverage does not enable live
   access or publishing.

## 2. Baseline evidence

### Existing project assets

| Area | Evidence | v4 interpretation |
|---|---|---|
| Governance | `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md` | Reuse, update master path/hash and add Skill governance. |
| Phase reports | `docs/phase_reports/phase_00.md`, `phase_01.md` | Historical v3 evidence; do not rerun or rewrite as v4. |
| Core schema | `core/models.py`, `core/database.py` | Reuse stable IDs, enums, foreign keys and hashes. Extend only by approved migration. |
| Config | `config/*.yaml`, `core/config.py` | Reuse deny-by-default and six-platform allowlist; add registry/schema references later. |
| Adapter boundary | `platforms/base_adapter.py` | Reuse typed capability/error/readback contract; add Skill metadata only through a controlled design task. |
| Architecture | `docs/architecture/*.md` | Reuse ADR, state, workbook and threat controls. Add Skill architecture docs/contract. |
| Tests | `tests/test_*.py` | Reuse offline tests; add skill static/eval/contract suites per phase. |
| Skill bundles | None in project: 0 `SKILL.md` files | No Skill is implemented or tested yet. |
| Registry/evals | No `Skills/skill_registry.yaml`; no `tests/skill_evals/` | New v4 workstream required. |

### Reference project

The WordPress reference contains a WordPress-specific Skill and workflow. Its
reusable principles are deterministic planning, stable IDs, explicit write
gates, readback/reconciliation, fail-closed QA, secret redaction and workbook
writeback. Its WordPress article structure, categories, media/Featured Image,
WordPress statuses, OAuth/site IDs and operational outputs remain excluded.
The reference root was not changed or used for side-effecting execution.

### Environment and discovery

The available reference virtual environment is Python 3.15.2 and lacks
Pydantic, HTTPX, PyYAML and pytest. Phase 1 was tested through `unittest`; this
is an environment limitation, not evidence that the v4 Skill system is
installed or discovered by Codex. Actual project-scoped Codex Skill discovery
is **NEEDS_REVIEW** and must be checked before selecting the canonical path for
runtime/development bundles.

## 3. Skill gap matrix — S01 to S23

Status meanings follow v4: `SPEC_READY` means the existing docs/contracts are
enough to write a real spec, not that a `SKILL.md` exists; `PLANNED` means the
skill is owned by a later phase; `BLOCKED` means a required owner/platform
decision is missing. No row is `IMPLEMENTED` or `TESTED` because no canonical
Skill bundle or Skill eval evidence exists.

| ID / slug | Kind / phase | Existing evidence | Gap and disposition | Status | Next task / test |
|---|---|---|---|---|---|
| S01 `social-backlink-entity` | D/R, P0 | AGENTS, status, v3 phase reports, six-platform config | Convert guardrails/lifecycle into canonical spec; keep code guards authoritative. | SPEC_READY | M-03; static front matter/allowlist/default-deny eval. |
| S02 `brand-entity-knowledge` | R, P1 | `BrandEntity`, `SourceEvidence`, `config/brand.yaml`, data-model ADR | Missing versioned knowledge snapshot, claim/evidence links and runtime output schema. | SPEC_READY | M-03; missing-evidence and version mismatch fixtures. |
| S03 `campaign-planning` | R, P2 | `Campaign`, `PostPlan` models only | No planner, deterministic rerun or quota reservation implementation. | PLANNED | P2.10; deterministic plan/quota evals. |
| S04 `target-url-verification` | R, P2 | `Target` model and security threat model only | No bounded verifier, redirect/SSRF/canonical/soft-404 implementation. | PLANNED | P2.10; redirect, private-IP, timeout and noindex fixtures. |
| S05 `content-angle-planning` | R, P2 | `Angle` model and reuse principles | No audience/placement/history angle planner. | PLANNED | P2.10; utility/link-optional/cross-platform fixtures. |
| S06 `pinterest-content` | R, P3 | Pinterest registry/object model only | No Pin renderer, asset/alt/link contract or template. | PLANNED | P3.09; 0/1/2-link and platform-format evals. |
| S07 `linkedin-content` | R, P3 | LinkedIn account URL and capability notes only | No identity-aware professional renderer or member/company gate. | PLANNED | P3.09; identity/claim/disclosure fixtures. |
| S08 `threads-content` | R, P3 | Threads object model in adapter registry | No conversational renderer or container/media constraints. | PLANNED | P3.09; independent-content/container fixtures. |
| S09 `x-content` | R, P3 | X object model and policy notes | No short-post renderer, URL entity or duplicate/thread-farm guard. | PLANNED | P3.09; length/URL/duplicate/policy fixtures. |
| S10 `tumblr-content` | R, P3 | Tumblr registry entry and docs gap | No NPF block/tag/alt renderer; exact current API contract still needs P4 evidence. | PLANNED | P3.09/P4.06; offline NPF fixtures then read-only evidence. |
| S11 `band-content` | R, P3 | BAND conditional registry entry and visibility model | No community utility renderer; group rules, membership and public/private scope unresolved. | BLOCKED | Owner/group decision; offline fixture only after scope is approved. |
| S12 `media-production` | R, P3 | `MediaAsset` model and security notes | No manifest, provenance/license/file validation or alt workflow. | PLANNED | P3.09; bad MIME/license/path/alt fixtures. |
| S13 `content-qa` | R, P3 | `qa_rules.yaml`, state/QA principles | No deterministic/editorial QA engine or revision-bound report. | PLANNED | P3.09; hard-fail/unknown/no-bypass evals. |
| S14 `duplicate-detection` | R, P2→3 | Canonical hash helper only | No normalized payload, lexical similarity or cross-platform history checker. | PLANNED | P2.10/P3.09; exact block/near-review fixtures. |
| S15 `backlink-entity-qa` | R, P3 | One-link rule in AGENTS/architecture | No structured-field link counter or entity/context report. | PLANNED | P3.09; 0/1/2 target-link fixtures. |
| S16 `platform-policy` | D/R, P0→4 | Phase 0 platform matrix and official-source links | No dated policy snapshot, freshness/verdict model or per-placement rule store. | SPEC_READY | M-03 and P4.09; stale/missing-policy fixtures. |
| S17 `human-approval` | D/R, P5 | Approval model, state machine and ADR exact-hash rules | No approval manager, CLI/import authentication or revoke/expire implementation. | SPEC_READY | P5.07; stale/revoked/wrong-revision/bulk-list evals. |
| S18 `api-capability-verification` | D, P4 | Six-platform capability contract and unverified registry | No token manager, authorized GET, scope/cost/readback evidence or evidence matrix. | SPEC_READY | P4.09; mock 401/403/429/expiry and no-POST tests. |
| S19 `publish-readback` | D/R, P6 | WriteContext/receipt contract and recovery docs | No publish orchestrator, durable outbox, actual readback or public-visibility comparison. | SPEC_READY | P6.09; timeout/mismatch/one-ID/no-false-success evals. |
| S20 `error-reconciliation` | D/R, P6 | State machine and adapter reconcile result type | No bounded reconciliation implementation or unknown-outcome quarantine. | SPEC_READY | P6.09; timeout-after-write/no-blind-retry/crash fixtures. |
| S21 `post-monitoring` | R, P8 | `MonitoringCheck` model and visibility enums | No bounded monitor, removal/pending/unknown classifier or alert/report job. | PLANNED | P8.09; 404/403/429 and no-repost fixtures. |
| S22 `performance-analysis` | R, P8 | No performance/reporting module; visibility distinctions documented | No cost/referral/API-public/community dashboard or authorized analytics connector. | PLANNED | P8.09; metric separation/attribution limitation fixtures. |
| S23 `universal-audit` | D, P0→9 | Phase reports, hashes, acceptance checklists and current audit work | Convert audit practice into canonical procedure with evidence map, retest and gate schema. | SPEC_READY | M-03 now; every later phase report and P9.08 full eval. |

### Summary counts

| Category | Count |
|---|---:|
| `SPEC_READY` | 8 (S01, S02, S16, S17, S18, S19, S20, S23) |
| `PLANNED` | 14 |
| `BLOCKED` | 1 (S11, BAND scope/permission/community evidence) |
| `IMPLEMENTED` | 0 |
| `TESTED` | 0 |
| Canonical `SKILL.md` files | 0 |
| Skill eval suites | 0 |

## 4. Skill dependency and phase impact

| Existing/accepted phase | v4 impact | Treatment |
|---|---|---|
| v3 Phase 0 | Adds P0.09 and S01/S16/S23 discovery. | Do not rerun. This gap analysis and registry draft are the corrective migration record. |
| v3 Phase 1 | Adds P1.09 and S02/registry/loader contract. | Do not rebuild schema. Add a small compatibility/spec task before Phase 2. |
| Phase 2 | Adds S03–S05 and S14. | First normal v4 development phase after approval; guards stay in core. |
| Phase 3 | Adds S06–S16, including six platform content scopes, media and QA. | Create only the bundles required by the content/QA implementation; BAND remains conditional. |
| Phase 4 | Adds S16/S18 evidence and read-only adapters. | All six may be investigated, but each remains disabled without evidence. |
| Phase 5 | Adds S17. | Approval code and Skill must agree on exact revision/payload hash. |
| Phase 6 | Adds S19/S20. | Skill may call orchestrator only; no direct POST/curl or permission bypass. |
| Phase 7 | Adds per-platform regression/mini-gates. | Do not clone renderers; update each platform Skill with its own evidence. |
| Phase 8 | Adds S21/S22. | Bounded monitoring/reporting; no auto-repost or ranking claims. |
| Phase 9 | Adds S23 full audit and all enabled-skill coverage. | Release remains owner-gated and live tests remain opt-in. |

## 5. Migration plan — proposed tasks, not yet approved for execution

| Task | Timing | Exact change | Acceptance / stop condition |
|---|---|---|---|
| V4-MIG-01 | Now | Update master-roadmap references/hash in AGENTS/status/decision/changelog; preserve v3 reports. | All context docs identify v4; no phase status or stable IDs reset. |
| V4-MIG-02 | Now | Add `Skills/skill_registry.yaml` with 23 records and `Skills/README.md`; no empty Skill bundles. | Unique S01–S23, valid phases/dependencies, six-platform allowlist, honest statuses, no secrets. |
| V4-MIG-03 | Before Phase 2 | Define Skill record/output/side-effect schema and runtime/development loader contract; choose canonical `.agents/skills` discovery only after environment verification. | Invalid path/cycle/unknown platform/secret/undeclared side effect rejected in planned tests; Codex discovery remains NEEDS_REVIEW until checked. |
| V4-MIG-04 | Before Phase 2 | Write real S01, S02, S16 and S23 specs only, with front matter, inputs/outputs, guards, stop conditions and references. | Each has positive/negative/blocked fixture plan; no direct remote write instructions; output includes ID/version/hash/evidence/timestamp. |
| V4-MIG-05 | Phase 2 | Implement S03–S05/S14 alongside planner, verifier, angle and duplicate guards. | Skill version and core guard trace in every result; deterministic and SSRF/duplicate evals pass. |
| V4-MIG-06 | Phase 3 | Implement S06–S16 content/media/QA/policy bundles and evals; separate renderers for all six. | 0/1/2-link, claim, asset, policy, duplicate and platform-format cases pass; BAND remains blocked if owner rules absent. |
| V4-MIG-07 | Phase 4 | Implement S18/token/read-only evidence and policy snapshot freshness. | Authorized GET only; no content POST; each platform evidence matrix complete or disabled. |
| V4-MIG-08 | Phase 5 | Implement S17 exact human approval procedure and sync/import guards. | No self-approval, stale/revoked/wrong revision/bulk mismatch accepted; 0 remote writes. |
| V4-MIG-09 | Phase 6/7 | Implement S19/S20 and per-platform mini-gate traces. | One intent/one remote ID, readback comparison, unknown quarantine, no blind retry. |
| V4-MIG-10 | Phase 8 | Implement S21/S22 bounded monitoring and performance reports. | Removed/pending/unknown and API/public/community/referral/cost metrics separated. |
| V4-MIG-11 | Phase 9 | Implement S23 full audit, discovery/runtime tests, security/eval coverage and release checklist. | All enabled skills have evidence; no critical guard gap; owner release approval required. |

## 6. Reuse/adapt/new decisions

### Reuse safely

- Stable IDs, SQLite foreign keys/migration pattern, canonical hashing and
  deny-by-default configuration.
- Adapter capability/error/readback concepts and the state/workbook/security
  design documents.
- Reference principles: deterministic planning, explicit approvals, redaction,
  reconciliation and fail-closed QA.

### Adapt

- `AGENTS.md`/phase gate process becomes Skill-aware.
- `core/models.py` and `platforms/base_adapter.py` gain Skill metadata only
  through an approved compatibility task; no silent payload/approval change.
- Phase reports gain Skill ID/version/eval evidence columns.
- WordPress workflow principles are translated to platform-neutral Skill
  contracts, never copied as WordPress logic.

### Create new

- `Skills/skill_registry.yaml` and canonical Skill bundle structure.
- Skill contract/loader validation, dependency-cycle checks and version pinning.
- `tests/skill_evals/` golden/negative/blocked fixtures per phase.
- S01/S02/S16/S23 specs before Phase 2; later bundles only with their phase.

### Exclude

- WordPress Skill files as runtime instructions.
- Any browser/manual-posting fallback, account creation, auto-engagement,
  direct curl/API commands inside Skills, credential values, fake evidence and
  platform additions outside the six-platform allowlist.

## 7. Decisions and owner approvals required

1. Accept v4 as the new master authority and this additive migration approach.
2. Approve V4-MIG-03/V4-MIG-04 before Phase 2, or specify a different canonical
   Codex Skill discovery path.
3. Confirm whether BAND gets an offline Skill spec now while live/community
   behavior remains blocked until group rules and permission evidence exist.
4. Confirm that the six-platform request means architecture/read-only coverage
   for all six, while live publishing remains individually gated.
5. Confirm Phase 2 approval separately. This roadmap update is not Phase 2
   approval and is never publish approval.

## 8. Audit exit

The project is in an in-progress v4 migration review, not a new project and not
an active development phase. No old phase was rerun, no code was rewritten, no
credential was accessed, no reference file was changed and no remote action was
performed. Stop here pending owner review of this gap analysis and migration
plan.

## 9. Post-approval update

The owner approved the migration plan and Phase 2 on `2026-12-10`. Phase 2
implemented the first migration slice without reopening v3 Phase 0/1:

- S03, S04, S05 and S14 now have real canonical Skill bundles, registry records
  marked `SPEC_READY`, runtime guard traces and static/eval evidence.
- Eight canonical bundles exist in total: S01, S02, S03, S04, S05, S14, S16 and
  S23.
- Current registry counts are `SPEC_READY=12`, `PLANNED=10`, `BLOCKED=1`;
  `IMPLEMENTED=0`, `TESTED=0` remain honest until the broader runtime/release
  evaluation contract is complete.
- Phase 2 report: `docs/phase_reports/phase_02.md`.
- The project is now stopped at the Phase 3 approval gate.

## 10. Post-Phase-3 update

The owner approved Phase 3 on `2026-12-10`. The content and QA migration slice
was completed locally without reopening v3 Phase 0/1 or performing any remote
action:

- Added S06–S13 and S15 canonical bundles, while S11 BAND remains explicitly
  `BLOCKED` until community, membership and permission evidence is approved.
- Added six distinct local platform templates/renderers for Pinterest, LinkedIn,
  Threads, X, Tumblr and BAND.
- Added evidence-backed brand snapshots, media authorization/type checks,
  exact/near duplicate handling, zero/one target-link enforcement, policy
  freshness gating, disclosure/utility QA and local Markdown previews.
- Registry audit is `SPEC_READY=20`, `PLANNED=2`, `BLOCKED=1`; 17 canonical
  `SKILL.md` bundles exist and no Skill is promoted to `IMPLEMENTED` or
  `TESTED`.
- The actual suite has 31 passing `unittest` tests. Compileall and static
  registry audits also passed.
- Phase 3 report: `docs/phase_reports/phase_03.md`.
- The project is now stopped pending explicit Phase 4 approval; Phase 4 is the
  first phase allowed to perform authorized read-only capability verification.

## 11. Phase 4 update

The owner approved Phase 4 on `2026-12-10`. The implementation slice is
complete for local/mock only:

- Added S18 `api-capability-verification` with required inputs, GET-only
  procedure, evidence output and stop conditions.
- Added metadata-only token handling, bounded GET transport, retry/rate budget,
  policy freshness and capability evidence matrix.
- Added six read-only adapter profiles and platform-specific exports; all six
  remain disabled by default.
- Actual Phase 4 test suite result is 39 passing `unittest` tests; compileall,
  registry and config audits passed. No live API
  read was attempted because no authorized token, endpoint evidence or explicit
  live-GET configuration was supplied.
- Phase 4 report: `docs/phase_reports/phase_04.md`.
- The project is stopped pending explicit Phase 5 approval.

## 12. Phase 5 update

The owner approved Phase 5 on `2026-12-10`. The local draft and human-review
slice is complete:

- Added S17 `human-approval`, local JSON/Markdown package and media manifest,
  exact revision approval snapshots, revoke/expiry/self-approval guards and
  mock-only dry-run result.
- Added additive SQLite schema v3 for `draft_packages` and
  `approval_snapshots`; existing schema/data are not reset.
- Added workbook export/import with SQLite authority, editable-field boundary,
  formula escaping, revision/hash conflict detection, backup and lock failure
  handling.
- Added offline CLI commands for draft/review/approve/revoke/sync/dry-run;
  there is still no live publish route.
- Actual Phase 5 suite result is 45 passing `unittest` tests; compileall,
  registry, config and CLI-help audits passed.
- Phase 5 report: `docs/phase_reports/phase_05.md`.
- The project is stopped pending explicit Phase 6 approval.

## 13. Phase 6 update

The owner approved Phase 6 on `2026-12-10`. The controlled pilot slice is
complete for local/mock execution:

- Added S19 `publish-readback` and S20 `error-reconciliation` bundles.
- Added durable intent/idempotency, preflight, kill-switch and mock adapter
  orchestration; a second create for the same exact revision is blocked.
- Added readback comparison and unknown-outcome quarantine. Timeout after a
  possible create performs one readback and never blindly retries; timeout
  before creation remains unknown.
- Actual Phase 6 suite result is 51 passing `unittest` tests; compileall,
  registry and config audits passed.
- No live write, credential, remote ID, public-visibility or pilot-success
  claim exists. Live pilot remains `BLOCKED` until real evidence and separate
  action approval are supplied.
- Phase 6 report: `docs/phase_reports/phase_06.md`.
- The project is stopped pending explicit Phase 7 approval.
