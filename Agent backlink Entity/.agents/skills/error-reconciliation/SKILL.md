---
name: error-reconciliation
description: Reconcile controlled pilot outcomes with bounded readback, quarantine unknown states and prohibit blind duplicate writes.
---
# Objective and non-goals

Classify timeout, 5xx, 429, crash, missing-ID, mismatch and eventual-readback
outcomes after a controlled attempt. This Skill does not republish, guess that
a post was absent, or claim visibility that was not observed.

# Triggers and exclusions

Trigger after S19 returns an uncertain or conflicting outcome. Exclude blind
retry, multiple POSTs for one idempotency key, browser lookup, public claims
from a private/authenticated-only response and unsupported readback endpoints.

# Required inputs and prerequisite checks

Require attempt ID, idempotency key, expected revision/payload/account/placement,
known remote ID if available, bounded readback capability, adapter error and
all existing evidence. Missing ID or readback permission yields `UNKNOWN`.

# Step-by-step procedure

1. Load the durable attempt and ensure no second create is in progress.
2. If a known ID exists, perform one bounded readback/own-object lookup.
3. Compare normalized account, placement, payload, target link, media and
   visibility fields to the exact expected record.
4. Classify `AUTHENTICATED_ONLY`, `PUBLIC_CONFIRMED`, `MISMATCH`, `UNKNOWN` or
   confirmed non-creation.
5. Persist the reconciliation and leave ambiguous outcomes quarantined for an
   operator; only an explicit later decision can authorize a retry.

# Mandatory rules and prohibited actions

- Timeout after a possible write is never retried automatically.
- A single 404/403 is not proof of non-creation or removal.
- Mismatch is not success and does not advance to monitoring.
- Public visibility, dofollow, indexing and ranking are separate claims.
- No direct POST/PUT/PATCH/DELETE is allowed.

# Core validators / permitted tools / side effects

Use `core/reconciliation.py`, `core/publish_orchestrator.py`,
`core/database.py` and the read-only adapter contract. Side effect class is
`READ_REMOTE` for an authorized bounded readback, otherwise `NONE`.

# Output schema and status codes

Return `skill_id=S20`, `skill_version`, `attempt_id`, `remote_object_id`,
`status`, `verification_status`, `visibility_status`, `reason`,
`retry_allowed=false` by default, `limitation`, `evidence_refs` and timestamp.
Outcomes include `VERIFIED`, `MISMATCH`, `UNKNOWN`, `NOT_FOUND` and
`REVIEW_REQUIRED`.

# Failure handling and stop conditions

Stop on missing attempt, unknown ID, readback permission failure, 429, budget
limit, conflicting records or unavailable required fields. Quarantine the
attempt and do not continue the batch.

# Acceptance criteria and evidence

Positive: matching known-ID readback resolves an unknown attempt without a
second create. Negative: mismatched payload/account/placement stops. Blocked:
timeout without known ID remains unknown and cannot be blindly retried.

# Examples (positive, negative, blocked)

- Positive: timeout-after-create plus matching readback returns
  `RECONCILED_NO_RETRY`.
- Negative: readback payload hash differs and returns `MISMATCH`.
- Blocked: timeout-before-create has no trustworthy non-creation evidence and
  remains `UNKNOWN`.

# Tests / evals / source references

Use `tests/test_phase6_pilot.py`, `core/reconciliation.py`,
`core/publish_orchestrator.py`, S19, the Phase 6 roadmap section and S23 audit.
