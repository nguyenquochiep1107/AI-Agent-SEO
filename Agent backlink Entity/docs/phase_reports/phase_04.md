# Phase 4 — Platform adapters read-only

## 1. Gate summary

- **Roadmap:** v4.0 API-only & Skill-driven
- **Roadmap SHA-256:** `A92525AB987F18B55F9B0882EAD93B68647A25C2CD08AA2A178F7221752B5811`
- **Owner approval:** 2026-12-10
- **Gate result:** `PASS_WITH_LIMITATIONS`
- **Implemented boundary:** local/mock GET-only contracts
- **Next action:** stop and wait for explicit Phase 5 approval

Phase 4 is not reported as live-complete. No authorized account, placement,
token, current policy snapshot or endpoint evidence was supplied, so no live
GET was attempted and all six platforms remain disabled.

## 2. Objective and scope

Implemented the Phase 4 read-only foundation for all six approved platforms:
Pinterest, LinkedIn, Threads, X, Tumblr and BAND.

In scope:

- metadata-only token references with expiry, refresh metadata, revoke and
  redaction;
- bounded GET-only HTTP transport with HTTPS host allowlist, timeout, retry,
  error mapping, rate headers and request budget;
- deterministic mock transport for 401/403/429/5xx and successful GETs;
- policy snapshot freshness/verdict contract for S16;
- capability evidence schema/matrix for S18;
- platform-specific read-only profiles and adapter exports;
- identity, placement, private BAND and LinkedIn member/organization guards.

Out of scope:

- OAuth login, token acquisition or token storage;
- live API reads, account verification or production/sandbox selection;
- POST/PUT/PATCH/DELETE, draft, container, upload, schedule or publish;
- automatic community joining, browser fallback or scraping;
- claiming public backlink, dofollow, indexing or ranking impact.

## 3. Completed roadmap tasks

| Task | Evidence | Result |
|---|---|---|
| P4.01 | `core/token_manager.py` | Env/keyring references only; expiry, metadata refresh, revoke, single-flight lock and redacted resolution. |
| P4.02 | `core/read_only_http.py`, `core/rate_limiter.py` | GET-only transport, HTTPS host allowlist, bounded timeout/retry, status mapping, rate headers and budget. Redirects are not followed. |
| P4.03 | `platforms/pinterest_adapter.py`, `platforms/read_only.py` | Pinterest profile for account/board/section/owned Pin/scope/sandbox evidence. |
| P4.04 | `platforms/x_adapter.py`, `platforms/read_only.py` | X profile for account/owned post/URL entities/app tier/protected/scope evidence. |
| P4.05 | `platforms/threads_adapter.py`, `platforms/read_only.py` | Threads profile for profile/owned thread/permissions/container-readback evidence. |
| P4.06 | `platforms/tumblr_adapter.py`, `platforms/read_only.py` | Tumblr profile for blog/owned post/draft-queue-if-permitted/NPF-readback evidence. |
| P4.07 | `platforms/linkedin_adapter.py`, `platforms/read_only.py` | LinkedIn identity/URN/product/scope/readback contract; member-to-organization mismatch is reviewed. |
| P4.07a | `platforms/band_adapter.py`, `platforms/read_only.py` | BAND key/group/sample/visibility contract; private groups are community-only. |
| P4.08 | `core/platform_evidence.py` | Evidence matrix records status, scopes, actions, cost, readback, visibility, policy hash and evidence hash. |
| P4.09 | S16, S18, `core/policy_snapshot.py`, tests | Policy freshness and API capability Skill contracts; missing evidence remains review/disabled. |

## 4. Files changed

Core:

- `core/token_manager.py`
- `core/read_only_http.py`
- `core/rate_limiter.py`
- `core/policy_snapshot.py`
- `core/platform_evidence.py`

Platform boundary:

- `platforms/read_only.py`
- `platforms/mock.py`
- `platforms/pinterest_adapter.py`
- `platforms/x_adapter.py`
- `platforms/threads_adapter.py`
- `platforms/tumblr_adapter.py`
- `platforms/linkedin_adapter.py`
- `platforms/band_adapter.py`

Skill, policy and tests:

- `.agents/skills/api-capability-verification/SKILL.md` — S18
- `docs/platform_policies/README.md`
- `tests/test_phase4_readonly.py`
- `tests/skill_evals/test_registry.py`
- `Skills/skill_registry.yaml`
- `AGENTS.md`, `PROJECT_STATUS.md`, `DECISION_LOG.md`, `CHANGELOG.md`

## 5. Tests and audits actually run

Executed using the existing external Python 3.15.2 environment because the
project-local environment and optional dependency installation remain deferred:

```text
& 'D:\Codex\Project\AI SEO Agent\Agent viết bài SEO\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test*.py' -v
Ran 39 tests in 0.165s
OK
```

Also executed successfully:

- `python -m compileall -q core platforms scripts tests`;
- registry validation: all 23 IDs, no dependency cycle,
  `SPEC_READY=20`, `PLANNED=2`, `BLOCKED=1`;
- config validation: six-platform allowlist and deny-by-default config PASS;
- canonical Skill inventory: 18 `SKILL.md` files;
- read-only adapter inventory: six platform-specific adapter exports plus mock;
- policy store presence and local evidence contract checks.

Covered negative/mock cases include non-GET rejection, host violation, 401,
403, 429, 5xx retry, token expiry, token refresh metadata, revoke, missing or
stale policy, LinkedIn identity mismatch, private BAND visibility, budget
exhaustion and authorization redaction.

Not run by design:

- no live API GET;
- no OAuth/token acquisition or keyring write;
- no remote policy fetch;
- no API write, draft, upload, schedule or publish;
- no `pytest` command because it is not installed in the available environment.

## 6. Acceptance checklist

- [x] Read-only registry covers exactly the six allowlisted platforms.
- [x] Read-only adapters expose no publish/write method.
- [x] Mock transport records GET only and redacts Authorization in test records.
- [x] HTTPS host allowlist, bounded timeout, retry, error mapping and budget
      are enforced.
- [x] Redirects are not followed by the read-only transport.
- [x] Token metadata supports expiry, refresh metadata, revocation and
      single-flight locking without storing a secret.
- [x] 401/403/429/5xx/expired-token cases remain review/blocked outcomes.
- [x] Policy missing or stale becomes `NEEDS_REVIEW`.
- [x] LinkedIn member identity cannot claim an organization page.
- [x] Private BAND visibility is `PRIVATE_COMMUNITY_ONLY`, not public evidence.
- [x] Capability evidence binds platform/account/placement/policy/timestamp and
      produces a deterministic evidence hash.
- [x] No live API read or content write was attempted.

## 7. Evidence and limitations

1. This phase proves the local/mock guard behavior, not account-specific API
   permission. A platform can become `SUPPORTED` only after authorized GET
   evidence is supplied through the explicit opt-in boundary.
2. No live pilot can be selected yet: all six accounts remain disabled and
   `NEEDS_REVIEW` for permission/policy/readback.
3. The actual current endpoint paths, scopes, cost tiers and readback behavior
   must be verified from official docs and the owner's account evidence before
   any remote GET.
4. S18 is `SPEC_READY`, not `TESTED` or `IMPLEMENTED`, until the broader
   runtime/evidence release evaluation is complete under the registry rules.
5. Phase 6 live publishing remains blocked because no authorized capability and
   readback evidence exists; Phase 4 approval never authorizes publishing.

## 8. Integrity and side-effect audit

- Reference files modified: **0**.
- Reference side-effecting scripts executed: **0**.
- Live API reads with credentials: **0**.
- Remote writes/publishes/schedules/media uploads: **0**.
- Credentials/tokens created, stored or printed: **0**.
- Existing database/config/workbook data reset or copied: **0**.

Reference baseline hashes remain unchanged:

```text
monthly_campaign.py              F03D433A59C9C1ACAB8E4C0EDAEC568F886903843A3A3189A58A591C0159CF28
batch_writer.py                  B7EE81F7D59133165EF36CA2EC2A3F0206C63A1695FBE3A7277D1B201BF2ECAC
wordpress_campaign_publisher.py 5290AB27487730C6E702688706387F6FDAE08A958EEEBBC63584D1E63F73D87E
```

## 9. Exit decision

Phase 4 is complete for the approved local/mock read-only boundary with
`PASS_WITH_LIMITATIONS`. The project is stopped at the **Phase 5 — Draft and
human review** approval gate. No Phase 5 work should begin until the owner
explicitly approves it.
