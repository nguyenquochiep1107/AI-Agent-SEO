# Phase 1 — Adapter contract and capability manifest

## Contract

Every platform adapter implements the same typed surface. The adapter receives a
validated account/placement and, for writes, a `WriteContext` issued by the
orchestrator. It cannot decide to bypass approval or enable itself.

| Operation | Default Phase 1 result |
|---|---|
| `capabilities` | Registry manifest; no network call. |
| `validate_account` | `NEEDS_REVIEW` until Phase 4 evidence. |
| `validate_placement` | `NEEDS_REVIEW` until owner/API evidence. |
| `render_content` | Contract placeholder; platform-specific renderers are Phase 3. |
| `preflight` | Deny if account, placement, policy or target is unresolved. |
| `create_draft` | `UNSUPPORTED` unless remote draft is proven and separately approved. |
| `publish` | `UNSUPPORTED` in Phase 1; no HTTP implementation. |
| `schedule` | `UNSUPPORTED` by default; local scheduler is the proposed route. |
| `readback` | `NEEDS_REVIEW` until Phase 4 adapter evidence. |
| `reconcile` | `NEEDS_REVIEW` until a remote object contract exists. |
| `detect_removed_or_hidden_post` | `NEEDS_REVIEW` until visibility evidence exists. |

## Capability status

`SUPPORTED` means the current adapter and account evidence support the operation;
`UNSUPPORTED` means the platform contract does not provide it or this project
does not implement it; `NEEDS_REVIEW` means documentation/account/permission or
readback evidence is incomplete. None of these statuses imply public indexing or
dofollow behavior.

## Six-platform registry

| Key | Object model | Known Phase 0 evidence | Current status |
|---|---|---|---|
| `pinterest` | Board / Pin | Board and Pin create/read docs; scopes need confirmation. | `NEEDS_REVIEW` |
| `linkedin` | Member or organization Post | `w_member_social` write path documented; member read is restricted. | `NEEDS_REVIEW` |
| `threads` | Container then published thread | Two-step create/publish and scopes documented. | `NEEDS_REVIEW` |
| `x` | Post | Create Post and read/URL entity evidence documented; tier/cost pending. | `NEEDS_REVIEW` |
| `tumblr` | Blog / NPF post | Official docs repository exists; exact contract pending. | `NEEDS_REVIEW` |
| `band` | Band post | Create, get and permission endpoints documented; `band_key` pending. | `NEEDS_REVIEW` |

## Error mapping

Adapters normalize failures to `AUTH`, `PERMISSION`, `VALIDATION`, `POLICY`,
`RATE_LIMIT`, `TRANSPORT`, `UNKNOWN_OUTCOME`, `READBACK_MISMATCH` or
`MODERATION`. Secrets and raw response bodies are not persisted by the base
contract.

## Write receipt

A receipt contains only redacted metadata: attempt ID, platform, remote object
ID if known, HTTP status class if permitted, idempotency key hash, timestamp,
remote write status, verification status, visibility status and next action.
