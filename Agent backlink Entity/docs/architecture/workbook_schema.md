# Phase 1 — Workbook schema and synchronization

SQLite is the source of truth. The workbook is a human review/operations view,
not a second command bus. Secrets and raw access tokens are forbidden.

## Sheets

| Sheet | User-editable | System-owned / protected |
|---|---|---|
| `ENTITY` | reviewed description, language, approved claims | IDs, evidence links, timestamps |
| `CAMPAIGNS` | objective, dates, timezone, enabled request, cap/budget | stable ID, computed status |
| `TARGETS` | input URL, topic, link policy, approval | canonical/final URL, verification status |
| `ACCOUNTS` | owner label, requested enablement | auth alias, remote ID, permission status |
| `PLACEMENTS` | placement approval, rules notes | account ID, remote ID, visibility evidence |
| `QUOTAS` | cap and budget proposal | reserved/consumed counters |
| `ANGLES` | audience, purpose, format suggestion | evidence and stable ID |
| `POST_PLAN` | review notes and requested due time | instance ID, state, revision, hashes |
| `DRAFTS` | human comments | content revision, payload/media hashes, QA result |
| `APPROVALS` | decision, reviewer and expiry | verified payload hash, imported timestamp |
| `PUBLISH_LOG` | none | intent, remote ID, readback and outcome |
| `MONITORING` | none | checks, visibility, link health |
| `AUDIT_LOG` | none | append-only events |
| `DASHBOARD` | none | derived aggregates and limits |

## Sync contract

1. Export reads a consistent SQLite snapshot and includes `row_revision` and
   `content_hash`.
2. Import accepts only editable columns and stable IDs; system-owned columns are
   ignored or rejected with an audit event.
3. Import compares the workbook revision/hash to the current database revision.
   A mismatch becomes `CONFLICT`; it never overwrites newer DB data.
4. Export writes a temporary workbook, validates it, optionally backs up the
   previous file, then atomically replaces the destination.
5. Locked-file or replacement failure becomes `writeback_status=FAILED`; remote
   publishing is never retried or rolled back because Excel is locked.
6. Formula-leading untrusted text is escaped before export to prevent formula
   injection. Preview paths are stored as paths, not embedded secrets.

## Stable control columns

`id`, `row_revision`, `status`, `approval_scope`, `content_revision`,
`payload_hash`, `source_updated_at_utc`, `sync_revision`, `last_sync_at_utc`.

## Phase 1 fixture

The round-trip fixture is a small workbook with `ENTITY`, `ACCOUNTS`,
`PLACEMENTS` and `POST_PLAN`, using only fake IDs and the six allowlisted platform
keys. It must prove that stable IDs and editable/system-owned boundaries survive
export/import without contacting a platform.
