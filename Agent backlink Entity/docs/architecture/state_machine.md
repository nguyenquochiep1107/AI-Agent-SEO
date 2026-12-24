# Phase 1 — State and recovery model

## Separate state dimensions

The system does not collapse workflow, remote write, verification, visibility or
Excel sync into one status. This prevents an authenticated GET, a pending
moderation result or a workbook error from being misreported as a public post.

| Dimension | Values / meaning |
|---|---|
| Workflow | Plan and human process state. |
| Remote write | Whether an intent was sent and whether the outcome is known. |
| Verification | What the authoritative readback proves. |
| Visibility | Public, authenticated-only, private/community, pending or unknown. |
| Writeback | Whether the local projection is synchronized. |

## Main path

```text
INPUT -> TARGET_VERIFIED -> PLACEMENT_APPROVED -> DRAFT_READY
      -> HUMAN_REVIEW -> APPROVED -> SCHEDULED_LOCAL (optional)
      -> PUBLISHING -> PUBLISHED_VERIFIED -> MONITORING
```

`PUBLISHED_VERIFIED` is allowed only when the required remote fields match the
approved payload. It does not mean Google indexed the URL or that a link is
dofollow.

## Required blocked/recovery states

`BLOCKED_TARGET`, `BLOCKED_ACCOUNT`, `BLOCKED_PLACEMENT`,
`COMMUNITY_RULES_REVIEW`, `DUPLICATE_CONTENT`, `LINK_NEEDS_REVIEW`,
`RATE_LIMITED`, `API_PERMISSION_REQUIRED`, `MODERATION_PENDING`,
`PUBLISH_FAILED`, `READBACK_FAILED`, `POST_REMOVED`, `WRITEBACK_PENDING`,
`APPROVAL_EXPIRED`, `APPROVAL_REVOKED`, `POLICY_NEEDS_REVIEW`,
`PUBLISH_OUTCOME_UNKNOWN`, `READBACK_MISMATCH`, `CANCELLED`,
`VISIBILITY_UNKNOWN`.

## Transition rules

- Only verified target and approved placement can enter `DRAFT_READY`.
- Only a human approval bound to the current revision/hash can enter `APPROVED`.
- Any content, target, placement or policy revision invalidates the approval.
- `PUBLISHING` requires emergency stop off, platform/account enabled, quota
  reservation, valid approval and a durable intent.
- A timeout, 5xx or connection drop after a possible write enters
  `PUBLISH_OUTCOME_UNKNOWN`; no automatic second POST is allowed.
- Readback mismatch enters `READBACK_MISMATCH`; it cannot be promoted by a score.
- API-verified but publicly unverified content stays `API_VERIFIED` with
  `visibility=UNKNOWN`, not `PUBLISHED_VERIFIED` under the strict pilot gate.
- Workbook failure after a successful remote result enters `WRITEBACK_PENDING`
  and never resets the remote result.
- Removed content is monitored and reported; it is not automatically reposted.

## Approval lock

The write boundary receives a `WriteContext` containing instance ID, revision,
payload hash, approval ID, approval scope, expiry and correlation ID. Adapters
cannot bypass this context or create a remote draft by default.
