---
name: x-content
description: Render a concise evidence-backed X post with optional link and no spam, duplicate or engagement automation.
---
# Objective and non-goals

Create a local X post package. Do not guess current limits, manipulate trends,
create duplicates or use the website as an automation fallback.

# Triggers and exclusions

Trigger for an approved X brand-profile angle. Exclude auto-replies, mentions,
likes, reposts, thread farms and unverified URL/cost assumptions.

# Required inputs and prerequisite checks

Require S05 angle, S16 policy snapshot, URL/link mode, account identity and
current capability evidence if limits are applied.

# Step-by-step procedure

1. Render one concise insight with a useful standalone meaning.
2. Include zero or one target link.
3. Keep limit/cost values external and evidence-backed.
4. Return a local revision for duplicate and content QA.

# Mandatory rules and prohibited actions

Do not use content variation to evade moderation or duplicate detection.

# Core validators / permitted tools / side effects

Use local renderer, duplicate checker and QA; side effect class `NONE`.

# Output schema and status codes

Return `skill_id=S09`, version, text, link count, input/content hash, policy
refs and timestamp.

# Failure handling and stop conditions

Stale policy, duplicate, unknown URL entity or unsupported limit becomes
`NEEDS_REVIEW`; no post call.

# Acceptance criteria and evidence

Golden length/URL fixtures use only verified limits; duplicate and spam-action
fixtures fail closed.

# Examples (positive, negative, blocked)

Positive sourced insight; negative duplicate thread farm; blocked unknown API
cost or identity.

# Tests / evals / source references

Use `templates/x/template.yaml`, `core/content_engine.py`, S09 fixtures and
the official X policy evidence.
