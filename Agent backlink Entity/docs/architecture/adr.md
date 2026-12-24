# Phase 1 ADR — Architecture decisions

Date: `2026-12-10`  
Status: **Accepted for Phase 1 foundation; live execution not authorized**

## ADR-001 — SQLite is the source of truth

The local SQLite database owns workflow state, approvals, attempts, readbacks,
quotas and audit events. Excel is a controlled human-facing projection. This
prevents stale spreadsheet values from becoming an implicit publish command.

Alternatives rejected: Excel-only storage (weak concurrency and auditability),
remote platform state as the source of truth (incomplete and platform-specific),
and a server database (unnecessary scope for the local MVP).

## ADR-002 — Excel is an approval and operations view

Workbook rows use stable IDs, row revisions and payload hashes. User-editable
fields are explicitly separated from system-owned fields. Sync is optimistic:
newer database revisions are never overwritten by an older workbook. Writes use
temporary-file replacement and a backup where the destination permits it.

## ADR-003 — Drafts are local by default

The content package and preview remain local. A remote draft is unsupported by
default and may be enabled only after a platform-specific capability and policy
gate. `publish_enabled=false`, `platform_enabled=false`, `quota=0` and
`emergency_stop=true` are the deny-by-default baseline.

## ADR-004 — Approval is bound to an exact revision

An approval is valid only for the exact instance, content revision, payload hash,
scope and expiry window. Any content or placement revision invalidates the
approval. Phase approval never authorizes publication.

## ADR-005 — Writes are single-intent and reconciled

The orchestrator records an intent and idempotency key before any remote write.
After a write, a platform readback or authoritative equivalent is required. A
timeout after a possible creation becomes `PUBLISH_OUTCOME_UNKNOWN`; the agent
must not blindly retry.

## ADR-006 — Adapters are capability plugins

All six allowlisted platforms have registry entries and the same typed contract:
Pinterest, LinkedIn, Threads, X, Tumblr and BAND. A capability may be
`SUPPORTED`, `UNSUPPORTED` or `NEEDS_REVIEW`. The base contract never assumes
draft, scheduling, public visibility, media or readback support.

## ADR-007 — Time and identity rules

Persist timestamps in UTC and display them in `Asia/Bangkok` (Vietnam local
operations use the same UTC+07:00 display convention). IDs are opaque stable
strings; content and approval hashes use SHA-256. Secrets are referenced by an
alias only and never stored in SQLite, Excel, fixtures or logs.

## ADR-008 — Phase 1 has no live adapter writes

The Phase 1 adapter surface can return explicit unsupported/needs-review
results, but it contains no platform HTTP implementation and no POST route.
Read-only API work begins in Phase 4 after credentials and permissions are
provided and verified.
