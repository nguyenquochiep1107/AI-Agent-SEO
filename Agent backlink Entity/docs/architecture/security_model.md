# Phase 1 — Threat model and security controls

| Threat | Control | Phase/status |
|---|---|---|
| SSRF in target verification | HTTPS/domain allowlist, bounded redirects, DNS/private-IP checks, no auth forwarding. | Design now; verifier Phase 2. |
| Credential leakage | `auth_ref` aliases only; env/keyring boundary; redaction; no secrets in DB, Excel, fixtures, prompts or terminal. | Required from Phase 1. |
| Prompt injection from source pages | Treat fetched text as untrusted evidence; isolate instructions from content; require evidence-backed claims and human review. | Design now; content Phase 3. |
| Path traversal | Resolve paths under approved project/media/output roots; reject absolute and `..` escapes. | Design now; implementation tests later. |
| Malicious media | MIME sniffing, size/dimension limits, actual hash, provenance/license and image policy checks. | Media QA Phase 3. |
| Excel formula injection | Escape untrusted cells beginning with `=`, `+`, `-` or `@`; protect system columns. | Workbook implementation Phase 5. |
| Duplicate remote write | Durable intent, unique idempotency key, one active attempt, reconcile before retry. | Contract now; orchestrator Phase 6. |
| Concurrency/race | SQLite transactions, foreign keys, unique constraints, reservation lock and optimistic workbook revisions. | Schema now; core Phase 2. |
| Wrong account/placement | Separate registry IDs, ownership and permission evidence; disabled until gates pass. | All six disabled now. |
| Policy/moderation harm | Official API only; no auto-engagement, mass posting, evasion or fake identity; stop on policy uncertainty. | Mandatory. |
| False SEO reporting | Separate API/public/community visibility and link/index evidence; `UNKNOWN` by default. | Mandatory. |
| Excess API spend | Explicit quota/budget, dry-run default and emergency stop. | Config now; rate/budget Phase 4. |

## Trust boundaries

1. Owner-reviewed entity/evidence and configuration.
2. Local SQLite and audit boundary.
3. Workbook user input boundary.
4. LLM/content boundary, where all external text is untrusted.
5. Platform adapter boundary, where every write is denied unless the
   orchestrator supplies an approved `WriteContext`.
6. Remote platform and public web, whose claims require readback evidence.

## Security acceptance for Phase 1

- No credential values exist in the repository or schema.
- Default config cannot publish or reserve a live quota.
- Unsupported and unverified capabilities return explicit statuses.
- Audit records are designed for redaction and never store request headers or
  access tokens.
- Live adapter HTTP code is intentionally absent from this phase.
