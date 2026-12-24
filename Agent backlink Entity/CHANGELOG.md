# CHANGELOG.md

## 2026-12-10

### Added

- Project governance: `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`.
- Phase 0 discovery documents under `docs/discovery/`.
- Phase 0 acceptance report under `docs/phase_reports/phase_00.md`.

### Not changed

- No implementation code was written.
- No reference project file was modified.
- No token, credential, workbook, database or operational output was copied.
- No remote API write, publish, schedule, media upload or account action was made.

## 2026-12-10 — Phase 1 started

### Added

- Architecture ADRs, data model, state machine, adapter contract, workbook
  schema and security model under `docs/architecture/`.
- Standard-library domain models, SQLite migration runner and safe config
  validation under `core/`.
- Deny-by-default configs for all six allowlisted platforms and their seeded
  owner-supplied account/placement URLs.
- Contract-only registry for Pinterest, LinkedIn, Threads, X, Tumblr and BAND;
  it returns explicit `UNSUPPORTED`/`NEEDS_REVIEW` and performs no network I/O.
- Phase 1 unit/fixture tests, pending actual test execution.

### Safety

- No credentials, API tokens, remote IDs or live platform calls were added.
- No publish, draft, schedule or media-upload route exists in Phase 1.

### Phase 1 gate

- Phase 1 completed with `PASS_WITH_LIMITATIONS` for offline architecture only.
- 11 tests passed through `unittest`; no live API or reference side effect.
- Waiting for explicit Phase 2 approval.

## 2026-12-10 — V4 roadmap migration review

### Added

- Adopted `SOCIAL_BACKLINK_ENTITY_ROADMAP_v4_API_ONLY_SKILL_DRIVEN.md` as the
  new master authority.
- Added `docs/architecture/skill_gap_analysis.md` with the S01–S23 matrix and
  additive migration plan.
- Added `Skills/README.md` and the 23-record draft registry at
  `Skills/skill_registry.yaml`.

### Not changed

- v3 Phase 0/1 were not rerun.
- No existing database/config/output was reset or deleted.
- No `SKILL.md` bundles were generated in bulk.
- No API call, credential access, publish, or reference-project modification.

## 2026-12-10 — Phase 2 started

- Owner approved the v4 migration plan and Phase 2.
- Phase 2 scope is limited to local core engine, read-only target verification
  primitives, Skill contract/evals and an offline CLI; live publishing remains
  disabled.

### Phase 2 gate

- P2.01–P2.10 completed with `PASS` for local/offline scope.
- 24 tests passed through `unittest`; compile and offline plan CLI checks passed.
- Eight real Skill bundles and the 23-record registry are present; no bulk empty
  Skills were generated.
- Waiting for explicit Phase 3 approval.

## 2026-12-10 — Phase 3 started

- Owner approved Phase 3.
- Scope is evidence-backed content packages, six platform-specific templates,
  media/link/entity/duplicate/policy QA and local previews only.
- Live API, remote draft, container, schedule and publish remain disabled.

## 2026-12-10 — Phase 3 completed

### Added

- Evidence-backed brand snapshot and claim-evidence blocking.
- Common content package with six platform-specific structured renderers.
- Local templates for Pinterest, LinkedIn, Threads, X, Tumblr and BAND.
- Local media validation, deterministic content/link/entity/policy/duplicate QA
  and Markdown human-review preview.
- S06–S13 and S15 canonical Skill bundles, registry updates and Phase 3 evals.
- Phase report: `docs/phase_reports/phase_03.md`.

### Phase 3 gate

- 31 tests passed through `unittest`; compileall and registry/static audits
  passed.
- No API read/write, credential access, remote draft, media upload, schedule,
  publish or reference-project side effect occurred.
- Waiting for explicit Phase 4 approval.

## 2026-12-10 — Phase 4 started

### Added

- GET-only HTTP boundary with HTTPS host allowlist, bounded retry/error mapping,
  mock transport and rate/read budget.
- Metadata-only token manager with expiry, refresh metadata, revocation and
  redacted handling.
- Dated policy snapshot/freshness contract and six-platform capability evidence
  matrix.
- Six read-only adapter profiles plus thin platform adapter exports.
- S18 `api-capability-verification` canonical Skill bundle and Phase 4 tests.

### Safety

- `remote_reads_enabled=false` by default.
- No live credentials, API endpoints, GET calls, POST calls, drafts, uploads,
  schedules or publishes were used.

## 2026-12-10 — Phase 4 completed

### Phase 4 gate

- P4.01–P4.09 local/mock read-only scope completed.
- 39 tests passed through `unittest`; compileall, registry and config audits
  passed.
- No live API GET, credential access, remote policy fetch, write, draft,
  upload, schedule or publish occurred.
- Waiting for explicit Phase 5 approval.

## 2026-12-10 — Phase 5 started

### Added

- Local draft package JSON/Markdown preview and media manifest.
- SQLite schema v3 for `draft_packages` and `approval_snapshots`.
- Exact-revision approval manager with self-approval, expiry, revoke and
  dry-run guards.
- SQLite-authoritative workbook export/import with conflict, formula-injection,
  backup and locked-writeback handling.
- CLI commands `draft`, `review`, `approve`, `revoke`, `sync` and
  `dry-run-publish`.
- S17 `human-approval` Skill bundle and Phase 5 tests.

### Safety

- Phase 5 approvals use `max_writes=0`.
- No remote draft, publisher, upload, schedule or API write was added.

## 2026-12-10 — Phase 5 completed

### Phase 5 gate

- P5.01–P5.07 local/dry-run scope completed.
- 45 tests passed through `unittest`; compileall, registry, config and CLI-help
  audits passed.
- Waiting for explicit Phase 6 approval.

## 2026-12-10 — Phase 6 started

### Added

- Controlled mock-pilot orchestrator with preflight, durable intent,
  idempotency, kill-switch, quota/approval/capability/readback checks and
  single-worker lock.
- Readback reconciliation with authenticated-only/public-confirmed distinction,
  mismatch/unknown quarantine and no-blind-retry behavior.
- Mock pilot adapter and S19/S20 Skill bundles/evals.

### Safety

- Mock mode only; no live adapter, credential or remote endpoint was enabled.
- No real POST, media upload, container, schedule or publish occurred.

## 2026-12-10 — Phase 6 completed

### Phase 6 gate

- P6.01–P6.09 mock/local scope completed.
- 51 tests passed through `unittest`; compileall, registry and config audits
  passed.
- Live pilot remains `BLOCKED` pending separately approved real action and
  account/placement/cost/readback evidence.
- Waiting for explicit Phase 7 approval.


## 2026-12-11 — Operator migrated from Codex to Claude Code

### Added

- `CLAUDE.md` (rules from `AGENTS.md`, current state, commands, Codex leftovers).

### Unchanged

- Python code, config, database, Skill registry statuses, `AGENTS.md`, `.codex/`.
- Publish OFF, dry-run ON, emergency stop ON, all six platforms disabled.

## 2026-12-11 — Timezone, tracking workbook, API connection guide

### Changed

- Default timezone `Asia/Ho_Chi_Minh` (D-0035). 51 tests passed.

### Added

- `Quản lý backlink/Quản lý backlink Entity/Tháng 12-2026/Quản lý backlink Entity.xlsx`
  (SOCIAL, INPUT_URL, QUY_TAC_NEN_TANG, KET_NOI_API, TONG_QUAN, HUONG_DAN).
- `docs/platform_policies/HUONG_DAN_KET_NOI_API.md`.

## 2026-12-11 — Connection tooling and step-by-step guide

### Added

- `scripts/oauth_platforms.py`, `scripts/connect_platform.py`, `scripts/check_connections.py`.
- `tests/test_connection_tools.py` (9 offline tests). Full suite: 60 passed.
- Rewrote `docs/platform_policies/HUONG_DAN_KET_NOI_API.md` as a click-by-click guide for all six platforms.

### Safety

- Scripts never create, schedule or publish content; check script is GET-only.

## 2026-12-14 — Connection progress, X dropped

### Changed

- Live read-only GET checks passed for Tumblr (2026-12-11), Threads and LinkedIn (2026-12-14); BAND app awaiting review; Pinterest app request in progress.
- X dropped by owner decision D-0039 (paid API); workbook KET_NOI_API row X set to `KHONG_DUNG_DUOC`.

## 2026-12-14 — Blogger, Bluesky, Mastodon connection tooling (D-0040)

### Added

- `scripts/oauth_platforms.py`: Blogger (Google OAuth, desktop loopback redirect, offline refresh), Bluesky (app-password session + refreshSession), Mastodon (pasted access token + instance).
- `scripts/check_connections.py`: GET-only probes for Blogger (`users/self/blogs`), Bluesky (`getSession` on the account PDS + public `getProfile`), Mastodon (`verify_credentials` + `/api/v2/instance` character limit). Account-dependent hosts (Mastodon server, `*.bsky.network` PDS) are added to the allowlist from env vars only.
- 6 offline tests (66 total, all pass).
- Guide sections PHẦN 7–9; workbook rows in QUY_TAC_NEN_TANG, KET_NOI_API, TONG_QUAN; SOCIAL platform dropdown extended.

### Not changed

- Core `ALLOWED_PLATFORMS`, configs, adapters, Skills; publish stays OFF.

## 2026-12-14 — First live test posts (D-0043)

- Added `scripts/publish_approved.py` (preview by default, `--confirm <MÃ BÀI>`, intent receipts, no blind retry) and 6 offline tests.
- ENT-001 published on Tumblr, Threads, LinkedIn; receipts in `outputs/publish_receipts/`.
- Workbook: KIEM_SOAT_BACKLINK (control sheet), GOP_URL (24 targets merged from 41 keywords).

## 2026-12-15 — Writing rules (D-0044)

- Added `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` and Vietnamese rule sections in S05, S06, S07, S08, S10, S11, S14.
- Added `docs/platform_policies/HUONG_DAN_SAMEAS_RANK_MATH.md`.
- Workbook KIEM_SOAT_BACKLINK: LOẠI ANCHOR, ANCHOR THỰC TẾ, ĐÃ INDEX? columns.

## 2026-12-15 — Daily 09:00 run (D-0048 … D-0050)

### Added

- `scripts/entity_daily.py` (plan / publish / record) and `tests/test_entity_daily.py`.
- `Skills/QUY_TRINH_CHAY_HANG_NGAY.md` and Claude skill template `Skills/claude_skill/entity-daily/`.
- `publish_approved.py`: per-round receipts (`lan`), token env read from the Windows User environment first.

### Changed

- All posting at 09:00 VN in one session, about 5 minutes apart (D-0048). Standing approval for the daily run (D-0050).

## 2026-12-17

### Changed

- Angle rule (D-0052): the angle must stay on the target page's core topic and the keyword's intent. Updated `Skills/QUY_TAC_VIET_BACKLINK_SOCIAL.md` (section 2 and the checklist), `Skills/QUY_TRINH_CHAY_HANG_NGAY.md`, `Skills/QUY_TRINH_VIET_BAI_BACKLINK_SOCIAL.md` and `.agents/skills/content-angle-planning/SKILL.md`.

### Operations

- Threads ENT-008 (off-topic) deleted by the owner and replaced with an on-topic post (D-0051).
