---
name: publish-readback
description: Run an explicitly approved controlled pilot through the orchestrator, persist intent and verify readback without false success or blind retry.
---
# Objective and non-goals

Coordinate one approved pilot attempt through the guarded orchestrator and
compare the returned object with the exact approved revision. This Skill does
not grant live-write permission, choose a platform, bypass preflight or call a
platform endpoint directly.

# Triggers and exclusions

Trigger only after S17 exact approval, S18 capability/readback evidence, S16
fresh policy, quota reservation and an explicit pilot decision. Exclude missing
readback, unknown capability, unresolved cost, emergency stop, batch wildcard,
browser fallback and any unapproved platform.

# Required inputs and prerequisite checks

Require DraftPackage, QA PASS, exact payload/revision hash, approved account and
placement, verified target, capability/readback/cost evidence, policy hash,
quota reservation, idempotency key and a current kill-switch value. Phase 6
local/mock tests require `mode=MOCK` and `max_writes=0`; live mode is separately
blocked until explicit real pilot approval.

# Step-by-step procedure

1. Revalidate every gate immediately before the attempt.
2. Create one durable intent and idempotency key in SQLite.
3. Call only the selected controlled adapter; never invoke a raw POST/curl or
   browser flow from this Skill.
4. Record a redacted receipt and exactly one known remote/mock object ID.
5. Perform one bounded readback and compare author/account, placement, payload,
   target link, media/visibility and public URL where available.
6. Mark authenticated-only, public-confirmed, mismatch or unknown explicitly.
7. Stop the remainder on 429, mismatch, permission error, moderation, budget
   exhaustion or unknown outcome; do not blind-retry.

# Mandatory rules and prohibited actions

- One intent maps to one idempotency key; a second attempt is blocked.
- No content is marked `PUBLISHED_VERIFIED` from mock or partial evidence.
- A private/authenticated-only result is not public backlink evidence.
- Timeout after a write never causes a second create request.
- Phase approval is not live action approval.

# Core validators / permitted tools / side effects

Use `core/publish_orchestrator.py`, `core/approval_manager.py`,
`core/reconciliation.py`, `core/database.py`, `core/state_machine.py` and an
approved adapter. Side effect is `CONTROLLED_WRITE` only after all live gates;
the Phase 6 implementation default is local/mock and produces no network I/O.

# Output schema and status codes

Return `skill_id=S19`, `skill_version`, `attempt_id`, `instance_id`,
`revision`, `payload_hash`, `idempotency_key`, `remote_write_status`,
`verification_status`, `visibility_status`, `remote_object_id`, `status`,
`reason`, `readback_limitation`, `evidence_refs` and `timestamp`.
Statuses include `BLOCKED`, `AUTHENTICATED_ONLY`, `PUBLIC_CONFIRMED`,
`RECONCILED_NO_RETRY`, `DUPLICATE_BLOCKED`, `STOPPED` and `UNKNOWN`.

# Failure handling and stop conditions

Stop before intent on failed preflight. After intent, quarantine unknown
outcomes; reconcile a known ID with GET/readback only. Never POST again because
of timeout, crash, 5xx or missing readback. Mismatch, 429 and kill switch stop
the remaining batch.

# Acceptance criteria and evidence

Positive: one mock create produces one ID and matching readback. Negative:
second execution is idempotency-blocked; mismatch stops. Blocked: missing
approval/capability/readback/cost or live approval prevents the attempt. A
successful result always carries actual readback evidence and visibility limits.

# Examples (positive, negative, blocked)

- Positive: mock pilot returns `AUTHENTICATED_ONLY` with `NOT_SENT` remote
  network semantics and one local mock ID.
- Negative: timeout after create is reconciled by one readback and no second
  create.
- Blocked: `emergency_stop=true` or live mode without separate approval.

# Tests / evals / source references

Use `tests/test_phase6_pilot.py`, `core/publish_orchestrator.py`,
`core/reconciliation.py`, S17/S18, the Phase 6 roadmap section and S23 audit.
