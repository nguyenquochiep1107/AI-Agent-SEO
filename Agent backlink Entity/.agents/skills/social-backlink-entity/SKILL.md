---
name: social-backlink-entity
description: Establish project scope, platform allowlist and deny-by-default lifecycle for the Social Backlink Entity Agent.
---
# Objective and non-goals

Establish the six-platform scope, phase gate, local-only default and safe
lifecycle. This Skill does not publish, authenticate accounts or grant tools.

# Triggers and exclusions

Trigger for roadmap updates, scope decisions, phase handoff and lifecycle
questions. Exclude new platforms, browser automation, fake identities and any
request that treats phase approval as publish approval.

# Required inputs and prerequisite checks

Require the active roadmap version/hash, project status, allowlist, account
registry and current phase. If any is missing or inconsistent, return
`NEEDS_REVIEW` and stop.

# Step-by-step procedure

1. Read the active roadmap and verify its hash.
2. Confirm the platform is one of Pinterest, LinkedIn, Threads, X, Tumblr or
   BAND.
3. Confirm `publish_enabled=false`, `quota=0` and `emergency_stop=true` unless
   a later, separately approved gate is being evaluated.
4. Record scope, evidence, blockers and owner decision references.
5. Return a versioned scope result for the core state machine.

# Mandatory rules and prohibited actions

Never add a platform, create an account, use a manual posting fallback, or
claim public/dofollow/indexed status from this Skill.

# Core validators / permitted tools / side effects

Use local registry/config/status readers only. The core config and orchestrator
remain authoritative. Side effect class: `NONE`.

# Output schema and status codes

Return `skill_id`, `skill_version`, `outcome`, `allowlisted_platforms`,
`roadmap_hash`, `reason_codes`, `evidence_refs`, `timestamp` and `revision`.
Outcomes: `PASS`, `BLOCKED`, `NEEDS_REVIEW`.

# Failure handling and stop conditions

Stop on roadmap hash mismatch, unknown platform, missing approval boundary or
unsafe default. Do not infer missing evidence.

# Acceptance criteria and evidence

Positive: all six platforms and deny defaults are present. Negative: an
unlisted platform is rejected. Blocked: missing roadmap/status stops the flow.

# Examples (positive, negative, blocked)

- Positive: plan a local Pinterest instance with quota zero.
- Negative: request a Reddit adapter; return `BLOCKED`.
- Blocked: missing current roadmap hash; return `NEEDS_REVIEW`.

# Tests / evals / source references

Use `Skills/skill_registry.yaml`, `AGENTS.md`, `core/config.py`,
`platforms/base_adapter.py` and the S01 static/eval fixtures. No direct remote
write instruction is permitted.
