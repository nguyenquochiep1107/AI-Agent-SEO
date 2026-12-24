# Phase 5 — Draft and human review

## 1. Gate summary

- **Roadmap:** v4.0 API-only & Skill-driven
- **Roadmap SHA-256:** `A92525AB987F18B55F9B0882EAD93B68647A25C2CD08AA2A178F7221752B5811`
- **Owner approval:** 2026-12-10
- **Gate result:** `PASS_WITH_LIMITATIONS`
- **Implemented boundary:** local JSON/Markdown draft, SQLite approval and
  workbook/mock dry-run only
- **Next action:** stop and wait for explicit Phase 6 approval

The limitation is intentional: Phase 5 does not create a remote draft,
container, schedule or post. Approval snapshots use `max_writes=0`; a phase
approval is not live-publish approval.

## 2. Objective and scope

Implemented P5.01–P5.07 for all six allowlisted platforms without adding any
remote write path.

In scope:

- local draft package as JSON plus Markdown preview and media manifest;
- explicit distinction between `LOCAL_DRAFT`, `NATIVE_DRAFT`, `CONTAINER` and
  `SCHEDULED_POST` metadata, with Phase 5 creation remaining local;
- exact human-review fields: text, target, account, placement, media, schedule,
  disclosure, QA, revision and hashes;
- approval snapshot with reviewer, scope, action, policy/placement hashes,
  media-manifest hash, schedule window, expiry and `max_writes`;
- self-approval rejection, exact revision/hash binding, expiry, revoke, deny and
  exact-list bulk approval;
- SQLite-authoritative workbook export/import with editable-field boundaries,
  backup, formula escaping, conflict detection and locked-writeback failure;
- CLI local commands and publisher-free dry-run.

Out of scope:

- remote draft/container/schedule/publish;
- OAuth, live API calls, media upload or platform write;
- treating an Excel `APPROVED` cell as authorization without explicit CLI
  confirmation and exact package binding;
- automatic approval, wildcard bulk approval or self-approval;
- resetting existing data or replacing SQLite authority with Excel.

## 3. Completed roadmap tasks

| Task | Evidence | Result |
|---|---|---|
| P5.01 | `core/draft_package.py` | JSON/Markdown local package, payload/package hash, media manifest and draft-kind contract. |
| P5.02 | `core/approval_manager.py`, `scripts/social_backlink.py` | Exact review output and explicit reviewer/scope/confirmation requirements. |
| P5.03 | `approval_snapshots` migration, `ApprovalManager.approve` | Snapshot includes revision, payload, account, placement, policy, media, schedule, max writes, expiry and timestamp. |
| P5.04 | `ApprovalManager.check/revoke`, `DraftStore` | Revoked/expired/mismatched packages deny; same revision with different package conflicts. |
| P5.05 | `core/workbook_sync.py` | SQLite-authoritative export/import, editable notes, conflict record, formula escaping, backup and atomic replace. |
| P5.06 | `scripts/social_backlink.py` | `draft`, `review`, `approve`, `revoke`, `sync`, `dry-run-publish`; no live publish command. |
| P5.07 | S17 `human-approval`, registry and tests | Canonical Skill procedure and exact revision/import guards. |

## 4. Files changed

Core:

- `core/database.py` — additive schema v3;
- `core/draft_package.py`;
- `core/approval_manager.py`;
- `core/workbook_sync.py`.

CLI/Skill/evals:

- `scripts/social_backlink.py`;
- `.agents/skills/human-approval/SKILL.md`;
- `Skills/skill_registry.yaml`;
- `tests/test_phase5_approval.py`;
- `tests/test_phase2_core.py` — offline CLI command inventory updated;
- `tests/skill_evals/test_registry.py`;
- `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md`;
- `docs/architecture/skill_gap_analysis.md`.

No persistent `social_backlink_workbook.xlsx` or operational draft output was
created in the repository; workbook/draft tests use temporary directories.

## 5. Tests and audits actually run

Executed with the existing external Python 3.15.2 environment:

```text
& 'D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test*.py' -v
Ran 45 tests in 0.353s
OK
```

Also executed successfully:

- `python -m compileall -q core platforms scripts tests`;
- registry validation: 23 IDs, no dependency cycle,
  `SPEC_READY=20`, `PLANNED=2`, `BLOCKED=1`;
- config validation: six-platform allowlist and deny-by-default settings;
- CLI help audit: `draft`, `review`, `approve`, `revoke`, `sync`,
  `dry-run-publish` present and no `publish` command;
- schema version audit: v3 with additive `draft_packages` and
  `approval_snapshots` tables.

Covered approval/workbook cases include exact revision approval, self-approval,
expiry, revoke, changed payload hash, exact non-empty bulk list, local preview
hash, workbook confirmation, editable notes, repeated import conflict,
writeback lock failure and publisher-free dry-run.

Not run by design:

- no remote draft/container/schedule/publish;
- no API write, media upload, OAuth or live credential use;
- no `pytest` command because it is not installed in the available environment.

## 6. Acceptance checklist

- [x] Local JSON package and Markdown preview contain the same exact payload
      hash.
- [x] Media manifest is included in the local package and approval snapshot.
- [x] Exact text, target, account, placement, media, schedule, QA, disclosure,
      version/revision are reviewable.
- [x] Self-approval is rejected.
- [x] Wrong revision/payload hash is denied.
- [x] Expired and revoked approvals are denied.
- [x] Bulk approval requires a concrete exact non-empty list.
- [x] Approval snapshot records policy/placement/media/schedule/max-write data.
- [x] SQLite remains authoritative; workbook edits cannot overwrite on hash or
      row-revision conflict.
- [x] Formula-leading workbook text is escaped on export.
- [x] Locked/failed workbook replacement returns failure and does not trigger a
      remote retry.
- [x] CLI dry-run returns `remote_write_status=NOT_SENT`.
- [x] No remote draft or publishing call was made.

## 7. Limitations and follow-up

1. Workbook lock behavior was tested with an injected replacement failure; no
   real interactive Excel lock was exercised in this offline environment.
2. `openpyxl` is available in the external test environment but is not yet
   installed in a project-local venv.
3. S17 remains `SPEC_READY`, not `TESTED`, under the registry's conservative
   promotion rule until the broader release/eval contract is completed.
4. Live publishing remains blocked until Phase 6 proves capability, approval,
   cost, readback and public-visibility evidence for a chosen platform.

## 8. Integrity and side-effect audit

- Reference files modified: **0**.
- Reference side-effecting scripts executed: **0**.
- Live API reads with credentials: **0**.
- Remote drafts/writes/publishes/schedules/media uploads: **0**.
- Credentials/tokens created, stored or printed: **0**.
- Existing operational data reset, copied or overwritten: **0**.

Reference baseline hashes remain unchanged:

```text
monthly_campaign.py              F03D433A59C9C1ACAB8E4C0EDAEC568F886903843A3A3189A58A591C0159CF28
batch_writer.py                  B7EE81F7D59133165EF36CA2EC2A3F0206C63A1695FBE3A7277D1B201BF2ECAC
wordpress_campaign_publisher.py 5290AB27487730C6E702688706387F6FDAE08A958EEEBBC63584D1E63F73D87E
```

## 9. Exit decision

Phase 5 is complete for the approved local/dry-run scope with
`PASS_WITH_LIMITATIONS`. The project is stopped at the **Phase 6 — Controlled
publishing pilot** approval gate. No Phase 6 work should begin until the owner
explicitly approves it.
