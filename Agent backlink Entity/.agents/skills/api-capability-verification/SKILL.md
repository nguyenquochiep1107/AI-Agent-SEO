---
name: api-capability-verification
description: Verify six-platform API identity, permissions, cost and readback through bounded authorized GET evidence without content writes.
---
# Objective and non-goals

Verify account, placement, identity, scope, cost, readback and visibility
capability for Pinterest, LinkedIn, Threads, X, Tumblr or BAND. This Skill
does not publish, create drafts, upload media, join communities or grant
permissions.

# Triggers and exclusions

Trigger in Phase 4 after owner approval when a read-only capability evidence
matrix is requested. Exclude content POST/PUT/DELETE, browser automation,
manual fallback, account creation, group joining and unsupported platforms.

# Required inputs and prerequisite checks

Require the v4 roadmap hash, platform allowlist, account/placement identifiers,
official policy snapshot, endpoint evidence, token reference and a bounded
GET-only client. Missing token, stale policy, missing endpoint or unknown
identity returns `NEEDS_REVIEW` or `BLOCKED`.

# Step-by-step procedure

1. Confirm the platform is one of the six allowlisted values.
2. Validate account identity and placement type locally; reject LinkedIn member
   identity when an organization page placement is requested.
3. Check the dated S16 policy snapshot and keep its hash in the evidence result.
4. Resolve only token metadata through the token manager; never store or print
   bearer material.
5. Use the bounded read-only client for authorized GET requests only.
6. Record observed account, placement, owned-object, permission, cost and
   visibility results in the S18 evidence matrix.
7. Keep unverified platforms disabled and classify private BAND visibility as
   community-only, never as public backlink evidence.

# Mandatory rules and prohibited actions

- No POST, PUT, PATCH or DELETE endpoint is available through this Skill.
- No permission is inferred from documentation or a public profile URL.
- No LinkedIn member URL is treated as an organization page identity.
- No BAND group is joined automatically; private visibility is not public.
- 401, 403, 429, timeout, stale policy and readback mismatch remain review or
  blocked outcomes.
- Phase 4 approval is not publish approval.

# Core validators / permitted tools / side effects

Use `core/token_manager.py`, `core/read_only_http.py`, `core/rate_limiter.py`,
`core/platform_evidence.py`, `core/policy_snapshot.py` and
`platforms/read_only.py`. Side effect class is `READ_REMOTE` only when the
owner has supplied the evidence and the adapter is explicitly enabled;
otherwise the default is `NONE`.

# Output schema and status codes

Return `skill_id`, `skill_version`, `evidence_id`, `platform`, `account_id`,
`placement_id`, `status`, `scopes`, `supported_actions`, `observed_actions`,
`cost_status`, `readback_status`, `public_visibility`, `policy_hash`,
`evidence_hash`, `reason_codes`, `evidence_refs`, `checked_at` and `timestamp`.
Statuses are `SUPPORTED`, `NEEDS_REVIEW` or `BLOCKED`.

# Failure handling and stop conditions

Stop on unknown platform, missing identity, missing endpoint evidence, stale
policy, missing/expired/revoked token, non-GET method, budget exhaustion,
permission failure or unverified readback. Do not retry a write because this
Skill has no write path.

# Acceptance criteria and evidence

Positive: mock authorized GETs produce a complete evidence record. Negative:
POST is rejected and a 403 remains review. Blocked: missing token/policy or
private BAND visibility prevents a public capability claim. Evidence must be
bound to the platform, account, placement, policy hash and checked timestamp.

# Examples (positive, negative, blocked)

- Positive: a mock account/placement/sample GET sequence records observed
  actions and `SUPPORTED` evidence.
- Negative: a request method of POST raises the read-only violation.
- Blocked: an expired token or missing policy returns `NEEDS_REVIEW` and keeps
  the platform disabled.

# Tests / evals / source references

Use `tests/test_phase4_readonly.py`, `tests/skill_evals/test_registry.py`,
`docs/discovery/platform_feasibility.md`, the v4 roadmap Phase 4 section,
`AGENTS.md` and `PROJECT_STATUS.md`. No live credential is included in a
fixture or report.
