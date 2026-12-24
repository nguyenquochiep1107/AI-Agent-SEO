# Phase 6 — Controlled publishing pilot

## 1. Gate summary

- **Roadmap:** v4.0 API-only & Skill-driven
- **Roadmap SHA-256:** `A92525AB987F18B55F9B0882EAD93B68647A25C2CD08AA2A178F7221752B5811`
- **Owner approval:** 2026-12-10
- **Gate result:** `PASS_WITH_LIMITATIONS`
- **Implemented boundary:** local/mock controlled pilot and reconciliation
- **Live pilot result:** `BLOCKED`
- **Next action:** stop and wait for explicit Phase 7 approval

Phase 6 approval authorized implementation and mock/sandbox-style testing. It
did not authorize a real remote write. No credential, live endpoint, real POST,
media upload, container, schedule or publish was used.

## 2. Objective and scope

Implemented the controlled pilot safety path for all six allowlisted platforms,
with the actual pilot adapter restricted to an in-memory mock.

In scope:

- preflight revalidation of QA, target, placement, capability, readback, policy,
  cost, quota, approval and kill switch;
- durable SQLite intent and idempotency key before the mock create;
- one-worker lock and duplicate-attempt block;
- mock create/readback adapter with deterministic failure modes;
- normalized account/placement/payload/target/visibility comparison;
- authenticated-only vs public-confirmed vs mismatch vs unknown classification;
- timeout-after-create reconciliation without a second create;
- timeout-before-create quarantine, 429 stop, mismatch stop and kill switch;
- S19/S20 Skill bundles and Phase 6 evals.

Out of scope:

- any live POST/PUT/PATCH/DELETE;
- media upload, Threads container, native draft or platform scheduling;
- real account/placement/cost/readback verification;
- public-visibility, indexing, dofollow, ranking or pilot-success claims;
- automatic retry after unknown outcome;
- enabling any platform for live execution.

## 3. Completed roadmap tasks

| Task | Evidence | Result |
|---|---|---|
| P6.01 | `PilotConfig`, `PublishOrchestrator.preflight` | Mock gate requires target, placement, capability, readback, policy, cost, quota, approval and kill-switch checks. Live mode is blocked locally. |
| P6.02 | `core/publish_orchestrator.py` | Durable intent, idempotency, attempt ID and single-worker lock before mock create. |
| P6.03 | `platforms/mock_pilot.py` | In-memory create/readback failure modes; no network transport or live write. |
| P6.04 | `core/reconciliation.py` | Exact account/placement/payload/target comparison and visibility limitations. |
| P6.05 | `ReconciliationEngine.reconcile_unknown` | Known-ID readback once; no blind second create; unknown remains quarantined. |
| P6.06 | orchestrator stop results and tests | 429, mismatch, unknown, timeout, kill switch and preflight failures stop the flow. |
| P6.07 | `PilotConfig.mode=MOCK` | Real pilot proposal is not executed; no platform was selected or enabled live. |
| P6.08 | existing SQLite/workbook guards | Mock result persists attempt/readback locally; no remote writeback path is invoked. |
| P6.09 | S19/S20 Skills, registry and tests | Publish/readback and error-reconciliation procedures are versioned and evaluated. |

## 4. Files changed

Core:

- `core/publish_orchestrator.py`
- `core/reconciliation.py`

Pilot adapter and Skills:

- `platforms/mock_pilot.py`
- `.agents/skills/publish-readback/SKILL.md` — S19
- `.agents/skills/error-reconciliation/SKILL.md` — S20
- `Skills/skill_registry.yaml`

Tests and governance:

- `tests/test_phase6_pilot.py`
- `tests/skill_evals/test_registry.py`
- `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md`
- `docs/architecture/skill_gap_analysis.md`

## 5. Tests and audits actually run

Executed with the existing external Python 3.15.2 environment:

```text
& 'D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test*.py' -v
Ran 51 tests in 0.450s
OK
```

Also executed successfully:

- `python -m compileall -q core platforms scripts tests`;
- registry validation: 23 IDs, no dependency cycle,
  `SPEC_READY=20`, `PLANNED=2`, `BLOCKED=1`;
- config validation: six-platform allowlist and deny-by-default settings.

The mock suite covered:

- one create/one readback;
- idempotency duplicate block;
- kill switch and missing capability preflight;
- timeout after create with one reconciliation readback;
- timeout before create with unknown quarantine;
- payload mismatch stop;
- 429 stop with `NOT_SENT`;
- mock public visibility downgraded to authenticated-only evidence.

Not run by design:

- no real POST or remote API call;
- no live readback, sandbox account, credential, media upload or schedule;
- no real pilot success claim;
- no `pytest` command because it is not installed in the available environment.

## 6. Acceptance checklist

- [x] Preflight revalidates all mandatory gates immediately before mock create.
- [x] Intent and idempotency key persist before the attempt.
- [x] A second exact attempt is blocked and does not create a duplicate.
- [x] Mock create/readback yields one local mock ID and one comparison.
- [x] Account, placement, payload and target-link mismatches stop the flow.
- [x] Authenticated-only and public visibility are distinguished; mock output
      cannot claim public confirmation.
- [x] Timeout after possible creation reconciles by readback only.
- [x] Timeout before creation remains unknown and is not blindly retried.
- [x] 429, kill switch and missing capability stop the flow.
- [x] S19/S20 procedures, registry records and tests exist.
- [x] No remote write or publish occurred.

## 7. Limitations and blockers

1. The pilot is **not live**. There is no authorized account, placement, cost,
   current readback evidence or separate real-action approval.
2. `MockPilotAdapter` creates only in-memory `mock_*` IDs; these are not remote
   platform IDs and cannot prove public visibility.
3. The orchestrator intentionally blocks `mode=LIVE`/`SANDBOX` in this local
   Phase 6 implementation until a later approved live integration boundary.
4. S19/S20 remain `SPEC_READY`, not `TESTED`, under the conservative Skill
   registry promotion rule.
5. Before any real pilot, Phase 6 must be reopened or a separately approved
   live sub-gate must provide account/placement, capability, cost, policy,
   approval, stop switch and readback evidence for one chosen platform.

## 8. Integrity and side-effect audit

- Reference files modified: **0**.
- Reference side-effecting scripts executed: **0**.
- Live API reads with credentials: **0**.
- Remote writes/publishes/schedules/media uploads: **0**.
- Real remote IDs or public-visibility claims: **0**.
- Credentials/tokens created, stored or printed: **0**.
- Existing operational data reset, copied or overwritten: **0**.

Reference baseline hashes remain unchanged:

```text
monthly_campaign.py              F03D433A59C9C1ACAB8E4C0EDAEC568F886903843A3A3189A58A591C0159CF28
batch_writer.py                  B7EE81F7D59133165EF36CA2EC2A3F0206C63A1695FBE3A7277D1B201BF2ECAC
wordpress_campaign_publisher.py 5290AB27487730C6E702688706387F6FDAE08A958EEEBBC63584D1E63F73D87E
```

## 9. Exit decision

Phase 6 is complete for the approved mock/local scope with
`PASS_WITH_LIMITATIONS`. The live pilot remains `BLOCKED`. The project is
stopped at the **Phase 7 — Mở rộng platform** approval gate. No Phase 7 work
should begin until the owner explicitly approves it.
