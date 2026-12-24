---
name: platform-policy
description: Record dated official platform policy and placement evidence and block stale or missing policy decisions.
---
# Objective and non-goals

Create a dated policy snapshot and verdict for one of the six allowlisted
platforms. This Skill does not grant API access or substitute for an
authorized capability check.

# Triggers and exclusions

Trigger before content QA, read-only capability checks and any controlled write.
Exclude unofficial endpoints, browser bypass, scraping against policy and
assumptions based only on a public profile URL.

# Required inputs and prerequisite checks

Require official source URLs, platform/placement, checked date, use case,
account mode and current roadmap allowlist.

# Step-by-step procedure

1. Confirm the platform is allowlisted.
2. Record official source URLs, version/date and the specific rule.
3. Separate documented capability from account-specific evidence.
4. Mark missing, stale or conflicting evidence as `NEEDS_REVIEW`.
5. Bind the verdict to the content/policy revision used by QA.

# Mandatory rules and prohibited actions

Never infer permission, cost, public visibility, dofollow or indexing from
documentation. Never use a policy gap as permission to post manually.

# Core validators / permitted tools / side effects

Use the platform feasibility matrix, policy evidence store and core preflight.
Official documentation reads are read-only evidence. Side effect class:
`READ_REMOTE` when an approved official document/API read is used.

# Output schema and status codes

Output `skill_id`, `skill_version`, `platform`, `placement_id`, `policy_hash`,
`verdict`, `evidence_refs`, `checked_at`, `fresh_until`, `reason_codes` and
`timestamp`. Verdicts: `PASS`, `NEEDS_REVIEW`, `BLOCKED`.

# Failure handling and stop conditions

Stop on stale/absent policy, unsupported use case, unknown community rule or
platform outside the allowlist.

# Acceptance criteria and evidence

Positive: a dated official rule is linked to a placement verdict. Negative: an
unofficial endpoint is rejected. Blocked: missing account-specific evidence
keeps the account disabled.

# Examples (positive, negative, blocked)

- Positive: X automation policy is recorded for a brand-profile use case.
- Negative: browser scripting is rejected.
- Blocked: BAND group rules are unavailable.

# Tests / evals / source references

Use `docs/discovery/platform_feasibility.md`, official-source links in the
roadmap, `AGENTS.md` and S16 fixtures. Policy freshness must be tested before
Phase 4/6 gates.
