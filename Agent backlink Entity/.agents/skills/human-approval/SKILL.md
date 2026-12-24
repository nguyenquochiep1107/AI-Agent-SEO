---
name: human-approval
description: Record explicit human review and exact-revision approval for local drafts without granting remote publishing permission.
---
# Objective and non-goals

Review a local draft package and record an approval snapshot bound to the exact
instance, revision, payload hash, account, placement, policy snapshot, media
manifest and expiry. This Skill does not self-approve, publish, create remote
drafts or convert an Excel cell into authorization.

# Triggers and exclusions

Trigger after S13/S15 QA has passed and an owner/reviewer explicitly requests
review or approval. Exclude missing QA, stale policy, unknown placement,
unverified identity, bulk wildcards, self-approval and any remote write.

# Required inputs and prerequisite checks

Require local DraftPackage JSON, Markdown preview, QA report, exact revision and
payload hash, target/link mode, account/placement IDs, media manifest, policy
and placement snapshot hashes, reviewer identity, scope and expiration. The
reviewer must be distinct from the package owner. Missing or mismatched data is
`DENIED` or `NEEDS_REVIEW`.

# Step-by-step procedure

1. Load the local JSON package and recompute the payload/package hashes.
2. Compare the Markdown preview metadata to the exact payload hash.
3. Confirm QA status is `PASS`, link/entity rules passed and the target remains
   optional rather than forced.
4. Show exact text, structured payload, target, account, placement, media,
   schedule window, disclosure, QA status and revision to the reviewer.
5. Require explicit reviewer, scope, expiry and confirmation; reject self-
   approval and non-empty bulk lists that are not exact instance/revision/hash
   entries.
6. Persist the approval and immutable snapshot in SQLite; export to workbook as
   a view only.
7. On revoke, expiry, edit, schedule/placement/account/media/policy change or
   payload hash mismatch, deny the next step and require review again.

# Mandatory rules and prohibited actions

- Never approve a revision different from the reviewed payload hash.
- Never let an AI or the package owner approve itself.
- Never treat workbook `APPROVED` text alone as authorization.
- Phase 5 approvals are local/dry-run only and have `max_writes=0`.
- Never call a publisher, remote draft endpoint, upload, schedule or browser.
- Bulk approval requires a concrete non-empty list of exact items; no wildcard.

# Core validators / permitted tools / side effects

Use `core/draft_package.py`, `core/approval_manager.py`,
`core/workbook_sync.py`, `core/database.py`, `core/content_qa.py` and the
workflow state guards. Side effect class is `LOCAL`; workbook import/export is
local filesystem I/O and never a remote authorization channel.

# Output schema and status codes

Return `skill_id=S17`, `skill_version`, `approval_id` when present,
`instance_id`, `revision`, `payload_hash`, `decision/status`, `reviewer`,
`scope`, `expires_at`, `snapshot_hash`, `reason_codes`, `evidence_refs` and
`timestamp`. Outcomes include `PASS`, `APPROVED`, `DENIED`, `REVOKED`,
`APPROVAL_EXPIRED`, `NEEDS_REVIEW` and `BLOCKED`.

# Failure handling and stop conditions

Stop on QA fail/review, missing preview, wrong hash, missing reviewer/scope,
self-approval, expired approval, revoke, workbook conflict, locked writeback
or any requested remote action. Keep the platform disabled and do not retry a
publish.

# Acceptance criteria and evidence

Positive: exact local draft with PASS QA produces a snapshot and dry-run result
with `remote_write_status=NOT_SENT`. Negative: self-approval, wrong revision,
expired or revoked approval is denied. Blocked: workbook conflict or unknown
policy requires a new review. Snapshot evidence includes all P5.03 fields.

# Examples (positive, negative, blocked)

- Positive: reviewer `owner-reviewer` approves revision 2 for `DRY_RUN_PUBLISH`
  with `max_writes=0`.
- Negative: package owner submits the approval or edits the payload after
  approval; the exact check denies it.
- Blocked: locked workbook returns `WRITEBACK_PENDING`/`FAILED` and never
  triggers a remote retry.

# Tests / evals / source references

Use `tests/test_phase5_approval.py`, `tests/test_workbook_fixture.py`,
`core/approval_manager.py`, `core/workbook_sync.py`, the Phase 5 section of the
v4 roadmap, `AGENTS.md` and `PROJECT_STATUS.md`.
