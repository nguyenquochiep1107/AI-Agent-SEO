---
name: target-url-verification
description: Verify an approved HTTPS target with bounded redirect and SSRF-aware read-only checks.
---
# Objective and non-goals

Normalize and classify an owner-approved target. This Skill does not add targets,
forward credentials, crawl arbitrary sites or change the target registry.

# Triggers and exclusions

Trigger before planning a link-bearing instance. Exclude HTTP targets,
credentials in URLs, private/reserved IPs, unbounded redirects and redirects
outside the approved domain.

# Required inputs and prerequisite checks

Require an approved URL, HTTPS/domain allowlist, timeout, redirect limit and an
injectable transport for deterministic tests.

# Step-by-step procedure

1. Normalize scheme/host/path and reject credentials or non-HTTPS.
2. Resolve the host and block private, loopback, link-local, reserved and
   multicast addresses.
3. Perform bounded GETs without auth forwarding.
4. Classify HTTP errors, soft 404, redirect loop/limit and noindex separately.
5. Return final/canonical URL and evidence; never infer ranking value.

# Mandatory rules and prohibited actions

No target is silently added. `noindex` is not classified as a broken link.
Unknown transport results require review, not a successful target status.

# Core validators / permitted tools / side effects

Use `TargetRegistry` and `TargetVerifier`. Side effect class: `READ_REMOTE` for
an explicitly invoked bounded GET; test fixtures use no network.

# Output schema and status codes

Output `skill_id`, `skill_version`, `input_url`, `final_url`, `canonical_url`,
`status`, `http_status`, `noindex`, `evidence`, `reason_codes` and `timestamp`.

# Failure handling and stop conditions

Stop on SSRF risk, redirect outside scope, loop, limit, timeout, transport error
or HTTP failure. Preserve the exact reason code.

# Acceptance criteria and evidence

Tests must cover redirect, private DNS, 4xx/5xx, soft 404, noindex and invalid
URL cases. No auth header or credential is sent.

# Examples (positive, negative, blocked)

- Positive: approved HTTPS target returns `VERIFIED`.
- Negative: an HTTP or credential-bearing URL is rejected.
- Blocked: DNS resolves to loopback or redirect leaves `fuwa.com.vn`.

# Tests / evals / source references

Use `core/target_registry.py`, `core/target_verifier.py`,
`docs/architecture/security_model.md` and S04 fixtures.
