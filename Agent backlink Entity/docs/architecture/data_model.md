# Phase 1 — Data model

## Principles

- SQLite is authoritative; Excel is a synchronized projection.
- Every record has a stable opaque ID and UTC `created_at`/`updated_at`.
- Platform identity, placement and verification are separate from workflow state.
- Missing evidence is represented as `NEEDS_REVIEW` or `UNKNOWN`, never inferred.
- Hashes identify the exact content/approval payload used by a write attempt.

## Core entities

| Entity | Purpose | Key relationships / invariants |
|---|---|---|
| `BrandEntity` | Fuwa3e identity and official source boundary. | One official URL; claims require evidence. |
| `SourceEvidence` | URL/file/reference for a factual claim. | Evidence can be cited by entity, angle or revision. |
| `Campaign` | Bounded objective, period, timezone and budget. | Only owner-approved campaigns can plan work. |
| `Target` | Canonical target URL and link policy. | One target is verified independently; link remains optional. |
| `Account` | Platform account identity and auth alias. | No token value; disabled until identity and permissions pass. |
| `Placement` | Board/profile/blog/group/post destination. | Belongs to an account; visibility and rules are explicit. |
| `Angle` | Audience/use case/content purpose. | Must cite evidence and fit the placement. |
| `PostPlan` | One deterministic planned instance. | Unique campaign/platform/account/placement/angle/target combination as designed. |
| `ContentRevision` | Immutable draft revision and payload hash. | Approval binds to one revision and hash. |
| `MediaAsset` | Local file provenance and content hash. | License/provenance and actual file hash are required before QA. |
| `Approval` | Human decision for an exact revision and scope. | Expiry/revocation/mismatch deny a write. |
| `PublishAttempt` | Durable write intent and outcome. | One active attempt per instance; unknown outcome is quarantined. |
| `RemoteObject` | Platform object reference and visibility. | Remote ID and URL are evidence, not assumptions. |
| `Readback` | Normalized authoritative response. | Stores observed fields and verification limitations. |
| `AuditEvent` | Append-only state and security event. | Redacted, correlated, timestamped; no secrets. |
| `QuotaReservation` | Atomic cap reservation. | Pending/unknown attempts count against the cap. |
| `Quota` | Cap, period, reservation and budget authority. | Cap zero is safe default; active reservations cannot exceed it. |
| `MonitoringCheck` | Bounded later re-read and target health. | Never auto-reposts or infers shadowbans. |
| `SyncRevision` | Workbook/database synchronization record. | Optimistic conflict check; no silent overwrite. |

## Enumerations

`platform_key`: `pinterest`, `linkedin`, `threads`, `x`, `tumblr`, `band` only.

`workflow_state`: `INPUT`, `TARGET_VERIFIED`, `PLACEMENT_APPROVED`,
`DRAFT_READY`, `HUMAN_REVIEW`, `APPROVED`, `SCHEDULED_LOCAL`, `PUBLISHING`,
`PUBLISHED_VERIFIED`, `MONITORING`, plus the blocked/recovery states documented
in `state_machine.md`.

`remote_write_status`: `NOT_SENT`, `INTENT_RECORDED`, `ACKNOWLEDGED`, `UNKNOWN`,
`FAILED_CONFIRMED`.

`verification_status`: `NOT_CHECKED`, `API_VERIFIED`, `PUBLIC_VERIFIED`,
`UNKNOWN`, `MISMATCH`, `FAILED`.

`visibility_status`: `UNKNOWN`, `PUBLIC`, `AUTHENTICATED_ONLY`, `PRIVATE`,
`COMMUNITY_ONLY`, `PENDING_MODERATION`, `RESTRICTED`, `REMOVED_CONFIRMED`.

`writeback_status`: `NOT_REQUIRED`, `PENDING`, `SYNCED`, `CONFLICT`, `FAILED`.

## Integrity rules

1. Foreign keys are enabled on every SQLite connection.
2. IDs are unique; remote IDs are unique within a platform/object type where
   known, but may remain null before Phase 4 evidence.
3. `ContentRevision.payload_hash` is SHA-256 of the canonical normalized payload.
4. `Approval.payload_hash` must equal the current revision before write.
5. `PublishAttempt.idempotency_key` is unique; uncertain writes cannot be reused.
6. A private BAND object is never counted as a public backlink.
7. `link_rel_observed` and `index_status` default to `UNKNOWN`.
